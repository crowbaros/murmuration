import json
import os
from pathlib import Path

import unreal as u

source = Path(os.environ["OUT"])
folder = "/Game/Vigil"
library = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()


def setp(obj, **kwargs):
    for key, val in kwargs.items():
        obj.set_editor_property(key, val)
    return obj


def assets(name):
    animated = name == "Witness"
    kind = (
        u.FBXImportType.FBXIT_SKELETAL_MESH
        if animated
        else u.FBXImportType.FBXIT_STATIC_MESH
    )
    ui = setp(
        u.FbxImportUI(),
        automated_import_should_detect_type=False,
        original_import_type=kind,
        mesh_type_to_import=kind,
        import_as_skeletal=animated,
        import_mesh=True,
        import_animations=animated,
        import_materials=False,
        import_textures=False,
        create_physics_asset=False,
        override_full_name=True,
    )
    mesh = ui.get_editor_property(
        "skeletal_mesh_import_data" if animated else "static_mesh_import_data"
    )
    setp(
        mesh,
        vertex_color_import_option=u.VertexColorImportOption.REPLACE,
        normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
        convert_scene=True,
        convert_scene_unit=True,
        transform_vertex_to_absolute=True,
        reorder_material_to_fbx_order=True,
    )
    if name == "Banks":
        setp(
            mesh,
            normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS,
        )
    if animated:
        setp(
            mesh,
            threshold_position=0.000001,
            threshold_uv=0.000001,
            threshold_tangent_normal=0.0001,
        )
        setp(ui, override_animation_name="Listen")
        setp(
            ui.get_editor_property("anim_sequence_import_data"),
            animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
            custom_sample_rate=60,
            use_default_sample_rate=False,
            import_bone_tracks=True,
            remove_redundant_keys=False,
        )
    else:
        setp(
            mesh,
            auto_generate_collision=False,
            build_nanite=False,
            combine_meshes=True,
            generate_lightmap_u_vs=False,
            build_reversed_index_buffer=False,
        )
    task = setp(
        u.AssetImportTask(),
        automated=True,
        destination_name=name,
        destination_path=folder,
        replace_existing=False,
        save=True,
        filename=str(source / (name + ".fbx")),
        options=ui,
        factory=u.FbxFactory(),
    )
    tools.import_asset_tasks([task])
    objects = task.get_objects()
    if not objects:
        raise ValueError(name)
    return [x.get_path_name() for x in objects]


def main():
    if library.does_directory_exist(folder) and library.list_assets(folder):
        raise FileExistsError(folder)
    if not library.does_directory_exist(folder) and not library.make_directory(folder):
        raise ValueError(folder)
    report = {}
    for file in [
        "Skylight.hdr",
        "North.png",
        "Gneiss.png",
        "Filaments.png",
        "Slate.png",
        "Shale.png",
        "Ripples.png",
        "Snowline.png",
    ]:
        tex = Path(file).stem
        task = setp(
            u.AssetImportTask(),
            automated=True,
            destination_name=tex,
            destination_path=folder,
            replace_existing=False,
            save=True,
            filename=str(source / file),
            factory=u.TextureFactory(),
        )
        tools.import_asset_tasks([task])
        if not task.get_objects():
            raise ValueError(file)
        if tex in {"Shale", "Slate", "Ripples", "Filaments", "Snowline"}:
            data = task.get_objects()[0]
            setp(
                data,
                compression_settings=u.TextureCompressionSettings.TC_BC7,
                srgb=True,
            )
            if not library.save_loaded_asset(data, False):
                raise ValueError(tex)
    for name in ["Stone", "Witness", "Banks", "Horizon", "Firth"]:
        report[name] = assets(name)
    for path in library.list_assets(folder, False):
        asset = library.load_asset(path)
        name = asset.get_name()
        if (
            isinstance(asset, u.AnimSequence)
            and name != "Listen"
            and not library.rename_asset(path, folder + "/Listen")
        ):
            raise ValueError(path)
    library.save_directory(folder, False, True)
    for path in library.list_assets(folder, False):
        asset = library.load_asset(path)
        row = {"name": asset.get_class().get_name()}
        if isinstance(asset, (u.SkeletalMesh, u.StaticMesh)):
            row["materials"] = [
                str(x.get_editor_property("material_slot_name"))
                for x in asset.get_editor_property(
                    "materials"
                    if isinstance(asset, u.SkeletalMesh)
                    else "static_materials"
                )
            ]
        elif isinstance(asset, u.Texture2D):
            if asset.get_editor_property(
                "compression_settings"
            ) == u.TextureCompressionSettings.TC_BC7 and asset.get_editor_property(
                "srgb"
            ):
                row["compression"] = "BC7"
        elif isinstance(asset, u.AnimSequence):
            row["length"] = asset.get_play_length()
        report[path] = row
    with (source / "import.json").open("x") as f:
        json.dump(report, f, indent=2)


main()
