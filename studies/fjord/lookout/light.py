import json
import os
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from choreography import framing

content = "/Game/Vigil"
level = content + "/TheShore"
editing = u.EditorLoadingAndSavingUtils
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
library = u.EditorAssetLibrary
vector = u.Vector
rot = u.Rotator
linear = u.LinearColor


def setp(obj, **kwargs):
    for key, val in kwargs.items():
        obj.set_editor_property(key, val)
    return obj


def asset(name):
    obj = library.load_asset(content + "/" + name)
    if not obj:
        raise ValueError(name)
    return obj


def spawn(kind, title, pos=(0.0, 0.0, 0.0), target=None):
    p = vector(*pos)
    angle = (
        u.MathLibrary.find_look_at_rotation(p, vector(*target))
        if target
        else rot(0, 0, 0)
    )
    obj = actors.spawn_actor_from_class(kind, p, angle, False)
    if not obj:
        raise ValueError(title)
    obj.set_actor_label(title)
    setp(obj, tags=[title])
    return obj


def materials(comp):
    for i, slot in enumerate(comp.get_material_slot_names()):
        comp.set_material(i, asset("M_" + str(slot)))


def scenery(name):
    prop = spawn(u.StaticMeshActor, name)
    comp = prop.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(asset(name))
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    materials(comp)
    if name in {"Firth", "Horizon"}:
        setp(comp, cast_shadow=False, affect_distance_field_lighting=False)
    return prop


def waiting():
    bird = spawn(u.SkeletalMeshActor, "Perch")
    comp = bird.get_component_by_class(u.SkeletalMeshComponent)
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_skeletal_mesh_asset(asset("Witness"))
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    data = comp.get_editor_property("animation_data")
    setp(
        data,
        anim_to_play=asset("Listen"),
        saved_looping=False,
        saved_playing=True,
        saved_position=0.0,
    )
    setp(comp, animation_data=data)
    materials(comp)
    return bird


def light(actor, type_, value, color):
    comp = actor.get_component_by_class(type_)
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_light_color(linear(*color, 1.0))
    comp.set_intensity(value)
    return comp


def soft(title, pos, target, color, value, size):
    actor = spawn(u.RectLight, title, pos, target)
    comp = light(actor, u.RectLightComponent, value, color)
    setp(
        comp,
        intensity_units=u.LightUnits.CANDELAS,
        source_width=size[0],
        source_height=size[1],
        attenuation_radius=440.0,
        cast_shadows=True,
    )
    comp.set_intensity(value)
    return actor


def air():
    sky = spawn(u.SkyLight, "Winter")
    comp = light(sky, u.SkyLightComponent, 0.875, (0.842, 0.927, 1))
    setp(
        comp,
        source_type=u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP,
        cubemap=asset("Skylight"),
        source_cubemap_angle=39.6,
        lower_hemisphere_is_black=True,
        lower_hemisphere_color=linear(0.028, 0.037, 0.053, 1),
    )
    sun = spawn(u.DirectionalLight, "Evening", (314, -1750, 361), (0, 0, 11))
    key = light(sun, u.DirectionalLightComponent, 0.9, (1, 0.738, 0.56))
    setp(key, light_source_angle=9.0, cast_shadows=True, specular_scale=0.0)
    haze = spawn(u.ExponentialHeightFog, "Channel")
    fog = haze.get_component_by_class(u.ExponentialHeightFogComponent)
    setp(
        fog,
        fog_density=0.0015,
        fog_height_falloff=0.12,
        fog_inscattering_luminance=linear(0.079, 0.117, 0.172, 1),
        start_distance=400.0,
        fog_max_opacity=0.536,
    )
    soft(
        "North_Window",
        (69, 122, 132),
        (7, 0, 28),
        (0.712, 0.818, 1.0),
        3.65,
        (126.0, 98.0),
    )
    soft("Snow", (-89, 73, 76), (0, 0, 18), (0.56, 0.724, 1.0), 2.5, (123.0, 67.0))
    soft(
        "Channel_Light",
        (92, -71, 20.8),
        (0, 0, 4.5),
        (0.945, 0.832, 0.718),
        1.16,
        (62.0, 24.0),
    )
    water = soft(
        "Reflected_Light",
        (41, 119, -57),
        (0, 0, 14),
        (0.55, 0.721, 1.0),
        6.26,
        (175.0, 48.0),
    )
    setp(water.get_component_by_class(u.RectLightComponent), specular_scale=0.0)
    soft(
        "Last_Break",
        (-102, -84, 110),
        (-2, 0, 19),
        (1.0, 0.713, 0.582),
        4.26,
        (124.0, 28.0),
    )


def camera():
    frame = framing(0, "fixed")
    eye = spawn(u.CineCameraActor, "Watch", frame.eye, frame.target)
    setp(eye, auto_activate_for_player=u.AutoReceiveInput.PLAYER0)
    comp = eye.get_cine_camera_component()
    setp(
        comp,
        filmback=setp(
            u.CameraFilmbackSettings(), sensor_width=36.0, sensor_height=15.0
        ),
        current_focal_length=frame.focal,
        current_aperture=frame.aperture,
        constrain_aspect_ratio=False,
        focus_settings=setp(
            u.CameraFocusSettings(),
            focus_method=u.CameraFocusMethod.MANUAL,
            manual_focus_distance=frame.focus,
            smooth_focus_changes=False,
        ),
    )
    tone = comp.get_editor_property("post_process_settings")
    values = {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_bias": 0.0,
        "auto_exposure_apply_physical_camera_exposure": False,
        "vignette_intensity": 0.22,
        "scene_fringe_intensity": 0.0,
        "bloom_intensity": 0.0,
        "motion_blur_amount": 0.0,
    }
    for name, value in values.items():
        setp(tone, **{"override_" + name: True, name: value})
    setp(comp, post_process_settings=tone, post_process_blend_weight=1.0)
    return eye


def main():
    if library.does_asset_exist(level):
        raise FileExistsError(level)
    world = editing.new_blank_map(False)
    for name in ["Banks", "Firth", "Horizon", "Stone"]:
        scenery(name)
    waiting()
    air()
    camera()
    names = [str(obj.get_actor_label()) for obj in actors.get_all_level_actors()]
    if not editing.save_map(world, level):
        raise ValueError("Map failed")
    with (Path(os.environ["OUT"]) / "scene.json").open("x") as f:
        json.dump(names, f, indent=2)


main()
