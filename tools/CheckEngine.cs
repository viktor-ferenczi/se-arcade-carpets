using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Xml.Serialization;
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
            "Definitions {0} groups {1} entries {2}",
            defs.CubeBlocks.Length,
            defs.BlockVariantGroups.Length,
            defs.CategoryClasses[0].ItemIds.Length
        );
        var type = typeof(Sandbox.Definitions.MyCubeBlockDefinition);
        var init = type.GetMethod(
            "SetMountPoints",
            BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public
        );
        int totalSealed = 0;
        foreach (var b in defs.CubeBlocks)
        {
            var d = new Sandbox.Definitions.MyCubeBlockDefinition();
            d.Size = b.Size;
            var args = new object[] { null, b.MountPoints, null };
            init.Invoke(d, args);
            d.MountPoints = (Sandbox.Definitions.MyCubeBlockDefinition.MountPoint[])args[0];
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
}
