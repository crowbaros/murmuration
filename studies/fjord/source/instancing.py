import bpy
from studio import Graph, attr, mesh


class Tree(Graph):
    def __init__(self, name):
        self.t = bpy.data.node_groups.new(name, "GeometryNodeTree")
        self.t.interface.new_socket(
            name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"
        )
        self.t.interface.new_socket(
            name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"
        )
        self.entry = self.node("NodeGroupInput")
        self.geometry = self.entry.outputs[0]
        self.t.is_modifier = True

    def attribute(self, name, mode="FLOAT"):
        return self.out("GeometryNodeInputNamedAttribute", name, [name], data_type=mode)

    def library(self, col):
        return self.out(
            "GeometryNodeCollectionInfo",
            col.name,
            [col, True, True],
            transform_space="ORIGINAL",
        )

    def instantiate(self, geo, col, index, scale, rotation):
        return self.out(
            "GeometryNodeInstanceOnPoints",
            "Place instances",
            [geo, True, self.library(col), True, index, rotation, scale],
        )

    def attach(self, ob, out):
        output = self.node("NodeGroupOutput", "", [out])
        self.arrange(output)
        m = ob.modifiers.new(self.t.name, "NODES")
        m.node_group = self.t
        return m


def scatter(name, col, library, positions, sizes, spins, ids, existing=None):
    ob = mesh(name, col, positions)
    attr(ob, "Height", sizes, "FLOAT")
    attr(ob, "Twist", spins)
    attr(ob, "Species", ids, "INT")
    if existing:
        ob.modifiers.new(existing.name, "NODES").node_group = existing
        return ob, existing
    g = Tree("Planting  •  size, lean and species")
    rotation = g.out(
        "FunctionNodeEulerToRotation",
        "Windward side",
        [g.attribute("Twist", "FLOAT_VECTOR")],
    )
    x = g.instantiate(
        g.geometry,
        library,
        g.attribute("Species", "INT"),
        g.attribute("Height"),
        rotation,
    )
    g.attach(ob, x)
    return ob, g.t
