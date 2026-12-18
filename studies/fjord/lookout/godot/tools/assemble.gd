extends SceneTree

const MATERIALS = {
    "Mantle": ["quills", {"silk": "Filaments", "gloss": 0.32}],
    "Flights": ["quills", {"silk": "Filaments", "gloss": 0.365}],
    "Ice": ["quills", {"silk": "Filaments", "blue": true, "gloss": 0.32}],
    "Bill": ["bill", {"silk": "Filaments", "polish": 0.326}],
    "Eye": ["iris", {"membrane": 0.0, "wetness": 0.71}],
    "Legs": ["scutes", {"softness": 0.55}],
    "Orbit": ["scutes", {"softness": 0.39}],
    "Stone": ["ledge", {"slate": "Slate", "veins": "Gneiss", "rain": 0.5}],
    "Fells": ["ridge", {"slate": "Slate", "shale": "Shale", "sea_mist": 1.0}],
    "Grove": ["ridge", {"slate": "Slate", "shale": "Shale", "sea_mist": 1.0, "pines": true}],
    "Horizon": ["cloud", {"clouds": "North", "seconds": 0.0, "light": 1.0}],
    "Firth": ["inlet", {"clouds": "North", "ripple": "Ripples", "snowline": "Snowline", "seconds": 0.0, "breeze": 0.7}]
}

var scene := Node3D.new()
var surfaces := {}
var performance: Animation

func _initialize() -> void:
    build.call_deferred()

func add(node: Node, title: String, parent: Node = scene) -> void:
    node.name = title
    parent.add_child(node)
    node.owner = scene

func include_children(node: Node) -> void:
    for child in node.get_children():
        child.owner = scene
        include_children(child)

func store(resource: Resource, destination: String) -> void:
    var error := ResourceSaver.save(resource, destination, ResourceSaver.FLAG_COMPRESS if destination.ends_with(".res") else 0)
    if error != OK:
        push_error("Could not save " + destination)
        quit(1)
    resource.take_over_path(destination)

func material(title: String) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    m.resource_name = title
    var description: Array = MATERIALS[title]
    m.shader = load("res://surfaces/%s.gdshader" % description[0])
    for parameter in description[1]:
        var value: Variant = description[1][parameter]
        if value is String:
            value = load("res://art/%s.png" % value)
        m.set_shader_parameter(parameter, value)
    store(m, "res://surfaces/%s.tres" % title)
    return m

func import_model(title: String) -> void:
    var model: Node3D = load("res://art/%s.fbx" % title).instantiate()
    model.scene_file_path = ""
    add(model, title)
    if title == "Witness":
        var player: AnimationPlayer = model.get_node("AnimationPlayer")
        performance = player.get_animation("Scene").duplicate(true)
        assert(is_equal_approx(performance.length, 12.0))
        for track in performance.get_track_count():
            performance.track_set_imported(track, false)
            performance.track_set_path(track, NodePath("Witness/" + str(performance.track_get_path(track))))
        player.free()
    include_children(model)
    for body: MeshInstance3D in model.find_children("*", "MeshInstance3D"):
        store(body.mesh, "res://geometry/%s.res" % title)
        body.lod_bias = 64.0
        if title != "Witness" and title != "Stone":
            body.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        else:
            body.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED
        for section in body.mesh.get_surface_count():
            var surface := body.mesh.surface_get_material(section).resource_name
            body.set_surface_override_material(section, material(surface))
            surfaces[surface] = str(scene.get_path_to(body)) + ":surface_material_override/%d:shader_parameter/" % section

func lighting() -> void:
    var world := WorldEnvironment.new()
    var env := Environment.new()
    var sky := Sky.new()
    var reflection := PanoramaSkyMaterial.new()
    reflection.panorama = load("res://art/Skylight.hdr")
    sky.sky_material = reflection
    env.sky = sky
    env.sky_rotation = Vector3(0.0, deg_to_rad(39.6), 0.0)
    env.background_mode = Environment.BG_SKY
    env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color = Color("b0c7e0")
    env.ambient_light_energy = 0.415
    env.ambient_light_sky_contribution = 0.0
    env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
    env.tonemap_mode = Environment.TONE_MAPPER_AGX
    env.tonemap_exposure = 1.15
    env.ssao_enabled = true
    env.ssao_radius = 0.023
    env.ssao_intensity = 1.18
    env.ssao_detail = 0.52
    world.environment = env
    add(world, "Winter")
    var evening := DirectionalLight3D.new()
    evening.light_color = Color("ffccad")
    evening.light_energy = 0.38
    evening.light_angular_distance = 3.0
    evening.light_specular = 0.014
    evening.shadow_enabled = true
    evening.shadow_bias = 0.024
    evening.shadow_normal_bias = 0.44
    evening.directional_shadow_max_distance = 3.8
    evening.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
    add(evening, "LowSun")
    evening.look_at(Vector3(-3.14, -3.5, 17.5))
    soft("NorthWindow", Vector3(0.69, 1.32, 1.22), Color("c3dcff"), 1.52, 0.23, 0.12)
    soft("Snow", Vector3(-0.89, 0.76, 0.73), Color("a2cbff"), 0.82, 0.32, 0.075)
    soft("Water", Vector3(0.41, -0.57, 1.19), Color("86b7e1"), 1.23, 0.33, 0.0)
    soft("Channel", Vector3(0.92, 0.208, -0.71), Color("ffdec2"), 0.57, 0.17, 0.39)
    soft("LastBreak", Vector3(-1.02, 1.10, -0.84), Color("ffd0b6"), 1.28, 0.28, 0.65)

func soft(title: String, point: Vector3, tint: Color, power: float, radius: float, gloss: float) -> void:
    var light := OmniLight3D.new()
    light.position = point
    light.light_color = tint
    light.light_energy = power
    light.light_size = radius
    light.light_specular = gloss
    light.omni_range = 4.4
    light.shadow_enabled = true
    light.shadow_bias = 0.019
    light.shadow_normal_bias = 0.31
    add(light, title)

func position(cm: Array) -> Vector3:
    return Vector3(cm[0], cm[2], cm[1]) * 0.01

func channel(take: Animation, path: String, kind: int = Animation.TYPE_VALUE) -> int:
    var index := take.add_track(kind)
    take.track_set_path(index, NodePath(path))
    return index

func make_take(title: String, lens: Array, blinks: Array, marks: Dictionary) -> Animation:
    var take: Animation = performance.duplicate(true)
    take.resource_name = title
    take.step = 1.0 / 60.0
    for mark in marks:
        take.add_marker(mark, marks[mark])
    var origin := channel(take, "Lens", Animation.TYPE_POSITION_3D)
    var rotation := channel(take, "Lens", Animation.TYPE_ROTATION_3D)
    var angle := channel(take, "Lens:fov")
    var distance := channel(take, "Lens:attributes:dof_blur_far_distance")
    var depth := channel(take, "Lens:attributes:dof_blur_near_distance")
    var amount := channel(take, "Lens:attributes:dof_blur_amount")
    for sample in lens:
        var at: float = sample[0]
        var eye := position(sample[1])
        var aim := position(sample[2])
        var focal: float = sample[3]
        var focus: float = sample[4] * 0.01
        var aperture: float = sample[5]
        take.position_track_insert_key(origin, at, eye)
        take.rotation_track_insert_key(rotation, at, Basis.looking_at(aim - eye).get_rotation_quaternion())
        take.track_insert_key(angle, at, rad_to_deg(2.0 * atan(18.0 / focal)))
        take.track_insert_key(distance, at, focus + 0.046)
        take.track_insert_key(depth, at, focus - 0.055)
        take.track_insert_key(amount, at, clampf(0.338 * pow(focal / 84.0, 2.0) * 1.3 / focus * 13.0 / aperture, 0.137, 0.407))
    var lid := channel(take, surfaces.Eye + "membrane")
    for sample in blinks:
        take.track_insert_key(lid, sample[0], sample[1])
    for part in ["Firth", "Horizon"]:
        var air := channel(take, surfaces[part] + "seconds")
        take.track_insert_key(air, 0.0, 0.0)
        take.track_insert_key(air, take.length, take.length)
    for ordinal in range(origin, amount + 1):
        take.track_set_interpolation_type(ordinal, Animation.INTERPOLATION_CUBIC)
        take.track_set_interpolation_loop_wrap(ordinal, false)
    store(take, "res://takes/%s.tres" % title)
    return take

func first_view() -> Error:
    var folder := "res://.godot/editor"
    var status := DirAccess.make_dir_recursive_absolute(folder)
    if status != OK:
        return status
    var file := "Lookout.tscn-editstate-%s.cfg" % "res://Lookout.tscn".md5_text()
    var state := ConfigFile.new()
    var selected: Array[NodePath] = [NodePath("Takes")]
    state.set_value("editor_states", "$selected_nodes", selected)
    state.set_value("editor_states", "3D", {
        "show_grid": false,
        "show_origin": false,
        "viewports": [{
            "position": Vector3(0.05, 0.22, 0.0),
            "distance": 0.89,
            "gizmos": false,
            "cinematic_preview": true,
        }],
    })
    state.set_value("editor_states", "Anim", {
        "visible": true,
        "player": NodePath("Takes"),
        "animation": "Approach",
        "track_editor_state": {"fps_mode": true, "fps_compat": false},
    })
    return state.save(folder.path_join(file))

func build() -> void:
    var schedule: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://tools/gesture.json"))
    DirAccess.make_dir_recursive_absolute("res://geometry")
    scene.name = "Lookout"
    root.add_child(scene)
    for model in ["Witness", "Stone", "Banks", "Firth", "Horizon"]:
        import_model(model)
    assert(surfaces.size() == MATERIALS.size())
    lighting()
    var camera := Camera3D.new()
    camera.keep_aspect = Camera3D.KEEP_WIDTH
    camera.near = 0.014
    camera.far = 45000.0
    var optics := CameraAttributesPractical.new()
    optics.dof_blur_near_enabled = true
    optics.dof_blur_far_enabled = true
    optics.dof_blur_near_transition = 0.72
    optics.dof_blur_far_transition = 1.81
    camera.attributes = optics
    add(camera, "Lens")
    camera.current = true
    var player := AnimationPlayer.new()
    add(player, "Takes")
    var library := AnimationLibrary.new()
    for title in schedule.cameras:
        var take := make_take(title, schedule.cameras[title], schedule.blinks, schedule.marks)
        library.add_animation(title, take)
    player.add_animation_library("", library)
    player.play("Approach")
    player.seek(339.0 / 60.0, true)
    player.pause()
    scene.set_script(load("res://lookout.gd"))
    var packed := PackedScene.new()
    var status := packed.pack(scene)
    if status != OK:
        push_error("Could not pack Lookout")
        quit(1)
        return
    store(packed, "res://Lookout.tscn")
    ProjectSettings.set_setting("application/run/main_scene", "res://Lookout.tscn")
    if ProjectSettings.save() != OK or first_view() != OK:
        push_error("Could not set the opening camera and take")
        quit(1)
        return
    print("Composed ", library.get_animation_list(), " with ", surfaces.size(), " material slots")
    quit()
