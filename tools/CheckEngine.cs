using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Xml.Serialization;
using Sandbox.Definitions;
using VRage;
using VRage.Game;
using VRage.ObjectBuilders;
using VRageMath;
using VRageRender.Import;

class CheckEngine
{
    static void Main()
    {
        var assembly = typeof(MyObjectBuilder_Sector).Assembly;
        MyObjectBuilderType.RegisterFromAssembly(assembly, true);
        MyXmlSerializerManager.RegisterSerializableBaseType(typeof(MyObjectBuilder_Base));
        MyXmlSerializerManager.RegisterFromAssembly(assembly);
        MyObjectBuilder_Definitions defs;
        using (var file = File.OpenRead("Mod/Data/ArcadeCarpets.sbc"))
            defs = (MyObjectBuilder_Definitions)
                new XmlSerializer(typeof(MyObjectBuilder_Definitions)).Deserialize(file);
        Console.WriteLine(
            "Definitions {0} groups {1} categories {2} entries {3}",
            defs.CubeBlocks.Length,
            defs.BlockVariantGroups.Length,
            defs.CategoryClasses.Length,
            defs.CategoryClasses.Sum(c => c.ItemIds.Length)
        );
        CheckGroups(defs);
        var type = typeof(MyCubeBlockDefinition);
        var init = type.GetMethod(
            "SetMountPoints",
            BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public
        );
        int totalSealed = 0;
        foreach (var b in defs.CubeBlocks)
        {
            var d = new MyCubeBlockDefinition();
            d.Size = b.Size;
            var args = new object[] { null, b.MountPoints, null };
            init.Invoke(d, args);
            d.MountPoints = (MyCubeBlockDefinition.MountPoint[])args[0];
            d.InitPressurization();
            var name = b.Id.SubtypeId;
            bool ramp = name.Contains("Slope1x") || name.Contains("Stairs");
            bool profile =
                name.Contains("SidePanel")
                || name.Contains("SlopedPanel")
                || name.Contains("RoundPanel");
            int width =
                name.Contains("Half") && !profile && name.Contains("Panel")
                    ? int.Parse(
                        name.Split(new[] { "Panel" }, StringSplitOptions.None)[1].Substring(0, 1)
                    ) / 2
                    : d.Size.X;
            bool all = name.Contains("Block") && !name.Contains("Half");
            bool vanillaSeal = new[]
            {
                "SlopedPanelDiagonal",
                "SlopedPanelBase",
                "SlopedPanelTip",
                "RoundPanelCurve",
                "RoundPanelInside",
            }.Any(name.Contains);
            if (b.IsAirTight != (all || vanillaSeal ? (bool?)true : null))
                throw new Exception(name + " pressure override");
            foreach (var cell in d.IsCubePressurized)
            foreach (var pair in cell.Value)
            {
                var face = pair.Key;
                var neighbor = cell.Key + face;
                bool exterior =
                    neighbor.X < 0
                    || neighbor.Y < 0
                    || neighbor.Z < 0
                    || neighbor.X >= d.Size.X
                    || neighbor.Y >= d.Size.Y
                    || neighbor.Z >= d.Size.Z;
                bool sealedFace =
                    exterior
                    && (
                        all
                        || (
                            !profile
                            && cell.Key.X < width
                            && (
                                face == Vector3I.Down
                                || (name.Contains("Center") && face == Vector3I.Up)
                                || (ramp && face == Vector3I.Forward)
                            )
                        )
                    );
                if ((pair.Value.ToString() == "PressurizedAlways") != sealedFace)
                    throw new Exception(name + " cell " + cell.Key + " face " + face);
                if (sealedFace)
                    totalSealed++;
            }
        }
        Console.WriteLine(
            "PASS engine pressurization {0} sealed mount faces across {1} definitions",
            totalSealed,
            defs.CubeBlocks.Length
        );

        var read = typeof(MyModelImporter).GetMethod(
            "LoadTagData",
            BindingFlags.Instance | BindingFlags.NonPublic
        );
        int count = 0;
        foreach (var b in defs.CubeBlocks)
        {
            if (b.MountPoints.Length < 1 || b.Components.Length < 1 || b.Id.TypeId.IsNull)
                throw new Exception(b.Model);
            var importer = new MyModelImporter();
            using (
                var stream = new BinaryReader(File.OpenRead("Mod/" + b.Model.Replace('\\', '/')))
            )
            {
                read.Invoke(importer, new object[] { stream, null });
                var tags = importer.GetTagData();
                if (tags.Count != 25 || ((Array)tags["Vertices"]).Length == 0)
                    throw new Exception(b.Model);
                count++;
            }
        }
        Console.WriteLine("Imported " + count + " models");
    }

    static void CheckGroups(MyObjectBuilder_Definitions defs)
    {
        // Populate only the size pairs needed by SE's variant resolver.
        var manager = MyDefinitionManager.Static;
        var set = typeof(MyDefinitionManager)
            .GetProperty("m_definitions", BindingFlags.NonPublic | BindingFlags.Instance)
            .GetValue(manager, null);
        var pairs = new Dictionary<string, MyCubeBlockDefinitionGroup>();
        set.GetType()
            .GetField("m_blockGroups", BindingFlags.NonPublic | BindingFlags.Instance)
            .SetValue(set, pairs);
        var blocks = new Dictionary<MyDefinitionId, MyCubeBlockDefinition>();
        foreach (var b in defs.CubeBlocks)
        {
            var d = new MyCubeBlockDefinition
            {
                Id = b.Id,
                CubeSize = b.CubeSize,
                BlockPairName = b.BlockPairName,
                Public = true,
            };
            blocks.Add(d.Id, d);
            if (!pairs.ContainsKey(d.BlockPairName))
                pairs[d.BlockPairName] = (MyCubeBlockDefinitionGroup)
                    Activator.CreateInstance(typeof(MyCubeBlockDefinitionGroup), true);
            pairs[d.BlockPairName][d.CubeSize] = d;
        }
        var categories = defs
            .CategoryClasses.Select(c => new MyGuiBlockCategoryDefinition
            {
                Name = c.Name,
                ItemIds = new HashSet<string>(c.ItemIds),
            })
            .ToArray();
        int count = 0;
        foreach (var g in defs.BlockVariantGroups)
        {
            var group = new MyBlockVariantGroup
            {
                Blocks = g.Blocks.Select(id => blocks[id]).ToArray(),
                Icons = g.Icons,
                DisplayNameString = g.DisplayName,
            };
            var overview = categories.Single(c => c.Name == "ArcadeCarpets");
            var category = categories.Single(c =>
                c != overview && c.HasItem(group.Blocks[0].Id.ToString())
            );
            foreach (var b in group.Blocks)
            {
                if (
                    overview.HasItem(b.Id.ToString())
                    != (b.BlockPairName == group.Blocks[0].BlockPairName)
                )
                    throw new Exception(b.Id + " unexpected overview membership");
                if (!category.HasItem(b.Id.ToString()))
                    throw new Exception(b.Id + " missing from " + category.Name);
                if (b.BlockVariantsGroup != null)
                    throw new Exception(b.Id + " assigned twice");
                b.BlockVariantsGroup = group;
            }
            group.Postprocess();
            if (
                group.Blocks.Count(b => b.GuiVisible) != 1
                || group.PrimaryGUIBlock != blocks[g.Blocks[0]]
            )
                throw new Exception(g.Id.ToString());
            foreach (var size in new[] { MyCubeSize.Large, MyCubeSize.Small })
            {
                var primary = group.BlockGroups[0][size];
                // SE fills the legacy stage list from each variant group during postprocessing.
#pragma warning disable CS0618
                if (
                    !primary.BlockStages.SequenceEqual(
                        group
                            .Blocks.Where(b => b != primary && b.CubeSize == size)
                            .Select(b => b.Id)
                    )
                )
                    throw new Exception(primary.Id.ToString());
                count += 1 + primary.BlockStages.Length;
#pragma warning restore CS0618
            }
        }
        if (count != blocks.Count)
            throw new Exception("Incomplete variant groups");
        Console.WriteLine(
            "PASS SE Postprocess {0} grid pairs, {1} group icons, {2} variants",
            pairs.Count,
            defs.BlockVariantGroups.Length,
            count
        );
    }
}
