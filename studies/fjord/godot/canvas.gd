extends RefCounted

const PICTURE = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
const SAMPLED = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
const COLOUR = RenderingDevice.TEXTURE_USAGE_COLOR_ATTACHMENT_BIT
const DEPTH = RenderingDevice.TEXTURE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT
const COPY = (
	RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
)
const FORMATS = {
	"Sint16x4": RenderingDevice.DATA_FORMAT_R16G16B16A16_SINT,
	"Sint16x2": RenderingDevice.DATA_FORMAT_R16G16_SINT,
	"Sint8x4": RenderingDevice.DATA_FORMAT_R8G8B8A8_SINT,
	"Uint8x2": RenderingDevice.DATA_FORMAT_R8G8_UINT,
	"Uint8x4": RenderingDevice.DATA_FORMAT_R8G8B8A8_UINT,
	"Float32x2": RenderingDevice.DATA_FORMAT_R32G32_SFLOAT,
	"Float32x3": RenderingDevice.DATA_FORMAT_R32G32B32_SFLOAT,
}

var local: bool
var rd: RenderingDevice
var shaders := {}
var formats := {}
var sources := {}
var pictures := {}
var geometries := {}
var pipelines := {}
var targets := {}
var bindings := {}
var owned: Array[RID] = []
var parameters: Array[RID] = []
var sets := {}
var parameter_size: int
var mip_pipeline := RID()
var linear := RID()


func _init(device: RenderingDevice, separate: bool) -> void:
	rd = device
	local = separate


func _hold(resource: RID) -> RID:
	assert(resource.is_valid())
	owned.push_back(resource)
	return resource


func _release(resources: Array) -> void:
	while not resources.is_empty():
		rd.free_rid(resources.pop_back())


func clear() -> void:
	for resource in bindings.values():
		rd.free_rid(resource)
	bindings.clear()
	for target in targets.values():
		_release(target.resources)
	targets.clear()
	_release(owned)


func _load_program(key: String) -> RID:
	var spirv := RDShaderSPIRV.new()
	var path := "res://runtime/" + key
	spirv.bytecode_vertex = FileAccess.get_file_as_bytes(path + ".vert.spv")
	spirv.bytecode_fragment = FileAccess.get_file_as_bytes(path + ".frag.spv")
	return _hold(rd.shader_create_from_spirv(spirv, key))


func _vertex_format(attributes: Array) -> int:
	if attributes.is_empty():
		return RenderingDevice.INVALID_FORMAT_ID
	var descriptions: Array[RDVertexAttribute] = []
	for attr in attributes:
		var vertex := RDVertexAttribute.new()
		vertex.location = int(attr.location)
		vertex.binding = int(attr.binding)
		vertex.stride = int(attr.stride)
		vertex.offset = int(attr.offset)
		vertex.frequency = (
			RenderingDevice.VERTEX_FREQUENCY_INSTANCE
			if attr.instance
			else RenderingDevice.VERTEX_FREQUENCY_VERTEX
		)
		vertex.format = FORMATS[attr.format]
		descriptions.append(vertex)
	return rd.vertex_format_create(descriptions)


func _sampling(repeat: bool) -> RID:
	var state := RDSamplerState.new()
	state.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	state.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	state.mip_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	state.repeat_u = (
		RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT
		if repeat
		else RenderingDevice.SAMPLER_REPEAT_MODE_CLAMP_TO_EDGE
	)
	state.repeat_v = state.repeat_u
	state.repeat_w = state.repeat_u
	state.max_lod = 32.0
	return _hold(rd.sampler_create(state))


func _uniform(slot: int, kind: int, resource: RID) -> RDUniform:
	var entry := RDUniform.new()
	entry.uniform_type = kind
	entry.binding = slot
	entry.add_id(resource)
	return entry


func _texture(
	size: Vector2i, usage: int, samples: int, levels: int, data := PackedByteArray()
) -> RID:
	var desc := RDTextureFormat.new()
	desc.width = size.x
	desc.height = size.y
	desc.texture_type = RenderingDevice.TEXTURE_TYPE_2D
	desc.format = RenderingDevice.DATA_FORMAT_D32_SFLOAT if usage == DEPTH else PICTURE
	desc.mipmaps = levels
	desc.usage_bits = usage
	desc.samples = (
		RenderingDevice.TEXTURE_SAMPLES_1 if samples == 1 else RenderingDevice.TEXTURE_SAMPLES_4
	)
	var raw: Array[PackedByteArray] = []
	if not data.is_empty():
		raw.append(data)
	var rid := rd.texture_create(desc, RDTextureView.new(), raw)
	assert(rid.is_valid())
	return rid


func _flat_blend(attachment: RDPipelineColorBlendStateAttachment) -> RDPipelineColorBlendState:
	var blend := RDPipelineColorBlendState.new()
	blend.attachments.push_back(attachment)
	return blend


func _make_mips(image: RID, levels: int, resources: Array) -> Array:
	var chain := []
	for level in levels:
		var slice := rd.texture_create_shared_from_slice(RDTextureView.new(), image, 0, level)
		assert(slice.is_valid())
		resources.append(slice)
		var layer := {"view": slice}
		if level > 0:
			var framebuffer := rd.framebuffer_create([slice])
			assert(framebuffer.is_valid())
			resources.append(framebuffer)
			var sample := _uniform(0, RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE, linear)
			sample.add_id(chain[level - 1].view)
			var group := rd.uniform_set_create([sample], shaders.filter, 0)
			resources.append(group)
			layer["framebuffer"] = framebuffer
			layer["group"] = group
			if not mip_pipeline.is_valid():
				mip_pipeline = _hold(
					rd.render_pipeline_create(
						shaders.filter,
						rd.framebuffer_get_format(framebuffer),
						RenderingDevice.INVALID_FORMAT_ID,
						RenderingDevice.RENDER_PRIMITIVE_TRIANGLES,
						RDPipelineRasterizationState.new(),
						RDPipelineMultisampleState.new(),
						RDPipelineDepthStencilState.new(),
						_flat_blend(RDPipelineColorBlendStateAttachment.new())
					)
				)
		chain.append(layer)
	return chain


func _downsample(chain: Array) -> void:
	for i in range(1, chain.size()):
		var layer = chain[i]
		var commands := rd.draw_list_begin(layer.framebuffer, RenderingDevice.DRAW_IGNORE_COLOR_0)
		rd.draw_list_bind_render_pipeline(commands, mip_pipeline)
		rd.draw_list_bind_uniform_set(commands, layer.group, 0)
		rd.draw_list_draw(commands, false, 1, 3)
		rd.draw_list_end()


func _level_count(size: Vector2i) -> int:
	return 1 + int(floor(log(maxi(size.x, size.y)) / log(2.0)))


func _load_pictures(flight: FjordFlight, meta: Dictionary) -> void:
	linear = _sampling(false)
	pictures.clamp = linear
	pictures.repeat = _sampling(true)
	var empty := _texture(Vector2i.ONE, SAMPLED, 1, 1, PackedByteArray([0, 0, 0, 0]))
	pictures.uPeaks = _hold(empty)
	pictures.uMirrors = empty
	var noise := RDTextureFormat.new()
	noise.width = 96
	noise.height = 96
	noise.depth = 96
	noise.texture_type = RenderingDevice.TEXTURE_TYPE_3D
	noise.format = RenderingDevice.DATA_FORMAT_R8G8_UNORM
	noise.usage_bits = SAMPLED
	pictures.uWeather = _hold(
		rd.texture_create(noise, RDTextureView.new(), [flight.picture("uWeather")])
	)
	for plate in meta.pictures:
		var size := Vector2i(plate[2][0], plate[2][1])
		var levels := _level_count(size)
		var image := _hold(_texture(size, COLOUR | SAMPLED | COPY, 1, levels))
		var src := _texture(size, COPY | SAMPLED, 1, 1, flight.picture(plate[0]))
		rd.texture_copy(
			src, image, Vector3.ZERO, Vector3.ZERO, Vector3(size.x, size.y, 1), 0, 0, 0, 0
		)
		var layers := _make_mips(image, levels, owned)
		_downsample(layers)
		if local:
			rd.submit()
			rd.sync()
		rd.free_rid(src)
		pictures[plate[0]] = image


func _load_meshes(flight: FjordFlight, meta: Dictionary) -> void:
	for key in meta.meshes:
		var shapes := []
		for i in meta.meshes[key].size():
			var shape: Dictionary = meta.meshes[key][i]
			var streams: Array[RID] = []
			var lengths := []
			for index in int(shape.streams):
				var bytes := flight.geometry(key, i, index)
				streams.append(_hold(rd.vertex_buffer_create(bytes.size(), bytes)))
				lengths.append(bytes.size())
			shape["buffers"] = streams
			shape["lengths"] = lengths
			shape["arrays"] = {}
			if shape.indexed:
				var data := flight.geometry(key, i, -1)
				var kind := (
					RenderingDevice.INDEX_BUFFER_FORMAT_UINT16
					if shape.short
					else RenderingDevice.INDEX_BUFFER_FORMAT_UINT32
				)
				var buffer := _hold(rd.index_buffer_create(int(shape.count), kind, data))
				shape["indices"] = _hold(rd.index_array_create(buffer, 0, int(shape.count)))
			shapes.append(shape)
		geometries[key] = shapes
	flight.release_geometry()


func prepare(flight: FjordFlight, meta: Dictionary) -> void:
	var manifest: Dictionary = JSON.parse_string(
		FileAccess.get_file_as_string("res://runtime/layout.json")
	)
	parameter_size = int(manifest.size)
	assert(parameter_size == meta.uniform_bytes)
	sources = manifest.textures
	shaders.filter = _load_program("filter")
	for key in sources:
		shaders[key] = _load_program(key)
		formats[key] = {"id": _vertex_format(meta.formats[key]), "attributes": meta.formats[key]}
	_load_pictures(flight, meta)
	_load_meshes(flight, meta)
	if not local:
		_warm_up(meta.pipelines)


func _warm_up(variants: Array) -> void:
	var outputs := {}
	for entry in variants:
		var spec := {"depth": entry[2], "samples": int(entry[3]), "mips": false, "size": [4, 4]}
		var key := Vector2i(int(spec.depth), spec.samples)
		if not outputs.has(key):
			outputs[key] = _allocate(spec)
		_pipeline({"shader": entry[0], "mode": entry[1]}, spec, outputs[key])
	for target in outputs.values():
		_release(target.resources)
	assert(pipelines.size() == variants.size())


func _target_key(name: String, panel) -> String:
	return name if panel == null else name + "/" + str(int(panel))


func _allocate(spec: Dictionary) -> Dictionary:
	var size := Vector2i(spec.size[0], spec.size[1])
	var samples := int(spec.samples)
	var levels := _level_count(size) if spec.mips else 1
	var image := _texture(size, COLOUR | SAMPLED | COPY, 1, levels)
	var resources := [image]
	var chain := []
	var base := image
	if spec.mips:
		chain = _make_mips(image, levels, resources)
		base = chain[0].view
	var draw := base
	if samples > 1:
		draw = _texture(size, COLOUR | COPY, samples, 1)
		resources.append(draw)
	var slots: Array[RID] = [draw]
	if spec.depth:
		var depth := _texture(size, DEPTH, samples, 1)
		resources.append(depth)
		slots.append(depth)
	var framebuffer := rd.framebuffer_create(slots)
	assert(framebuffer.is_valid())
	resources.append(framebuffer)
	return {
		"texture": image,
		"samples": samples,
		"size": size,
		"depth": spec.depth,
		"resources": resources,
		"chain": chain,
		"base": base,
		"draw": draw,
		"framebuffer": framebuffer,
		"format": rd.framebuffer_get_format(framebuffer)
	}


func _prepare_targets(passes: Array) -> void:
	var removed := targets.keys()
	var fresh := []
	for spec in passes:
		var key := _target_key(spec.name, spec.panel)
		if (
			targets.has(key)
			and targets[key].size == Vector2i(spec.size[0], spec.size[1])
			and targets[key].samples == int(spec.samples)
			and targets[key].depth == spec.depth
		):
			removed.erase(key)
		else:
			fresh.append(spec)
	if fresh.is_empty() and removed.is_empty():
		return
	for group in bindings.values():
		rd.free_rid(group)
	bindings.clear()
	for key in removed:
		_release(targets[key].resources)
		targets.erase(key)
	for spec in fresh:
		targets[_target_key(spec.name, spec.panel)] = _allocate(spec)


func _select_image(key: String, panel) -> RID:
	if targets.has(_target_key(key, panel)):
		return targets[_target_key(key, panel)].texture
	if targets.has(key):
		return targets[key].texture
	return pictures[key]


func _images(program: String, panel) -> RID:
	var key := _target_key(program, panel)
	if not bindings.has(key):
		var entries: Array[RDUniform] = []
		for slot in sources[program]:
			var kind := (
				RenderingDevice.UNIFORM_TYPE_SAMPLER
				if int(slot) < 3
				else RenderingDevice.UNIFORM_TYPE_TEXTURE
			)
			var source := _select_image(sources[program][slot], panel)
			entries.append(_uniform(int(slot), kind, source))
		bindings[key] = rd.uniform_set_create(entries, shaders[program], 1)
		assert(bindings[key].is_valid())
	return bindings[key]


func _upload(data: PackedByteArray, count: int) -> void:
	assert(data.size() == count * parameter_size)
	while parameters.size() < count:
		parameters.append(_hold(rd.uniform_buffer_create(parameter_size)))
	for i in count:
		var bytes := data.slice(i * parameter_size, (i + 1) * parameter_size)
		rd.buffer_update(parameters[i], 0, parameter_size, bytes)


func _parameter_set(program: String, index: int) -> RID:
	var key := program + "/" + str(index)
	if not sets.has(key):
		var entry := _uniform(0, RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, parameters[index])
		sets[key] = _hold(rd.uniform_set_create([entry], shaders[program], 0))
	return sets[key]


func _blend_mode(mode: String) -> RDPipelineColorBlendState:
	var attachment := RDPipelineColorBlendStateAttachment.new()
	if mode == "Depth":
		attachment.write_r = false
		attachment.write_g = false
		attachment.write_b = false
		attachment.write_a = false
	elif mode in ["Over", "Transparent", "Flat", "Shadow", "Torrent"]:
		attachment.enable_blend = true
		attachment.src_color_blend_factor = RenderingDevice.BLEND_FACTOR_ONE
		attachment.src_alpha_blend_factor = RenderingDevice.BLEND_FACTOR_ONE
		attachment.dst_color_blend_factor = RenderingDevice.BLEND_FACTOR_ONE_MINUS_SRC_ALPHA
		attachment.dst_alpha_blend_factor = RenderingDevice.BLEND_FACTOR_ONE_MINUS_SRC_ALPHA
		if mode == "Shadow":
			attachment.dst_color_blend_factor = RenderingDevice.BLEND_FACTOR_ONE_MINUS_SRC_COLOR
		if mode == "Torrent":
			attachment.src_color_blend_factor = RenderingDevice.BLEND_FACTOR_SRC_ALPHA
			attachment.src_alpha_blend_factor = RenderingDevice.BLEND_FACTOR_ZERO
			attachment.dst_alpha_blend_factor = RenderingDevice.BLEND_FACTOR_ONE
	return _flat_blend(attachment)


func _pipeline(item: Dictionary, spec: Dictionary, target: Dictionary) -> RID:
	var key: String = item.shader + "/" + item.mode + "/" + str(target.format)
	if pipelines.has(key):
		return pipelines[key]
	var prim := RenderingDevice.RENDER_PRIMITIVE_TRIANGLES
	if item.shader in ["birds", "shadow", "canopy", "torrent", "spray"]:
		prim = RenderingDevice.RENDER_PRIMITIVE_TRIANGLE_STRIPS
	var raster := RDPipelineRasterizationState.new()
	raster.cull_mode = RenderingDevice.POLYGON_CULL_DISABLED
	var depth := RDPipelineDepthStencilState.new()
	depth.enable_depth_test = spec.depth and item.mode != "Screen"
	depth.enable_depth_write = (
		depth.enable_depth_test and item.mode not in ["Transparent", "Torrent"]
	)
	depth.depth_compare_operator = RenderingDevice.COMPARE_OP_LESS_OR_EQUAL
	var quality := RDPipelineMultisampleState.new()
	quality.sample_count = (
		RenderingDevice.TEXTURE_SAMPLES_4
		if spec.samples == 4
		else RenderingDevice.TEXTURE_SAMPLES_1
	)
	var program := rd.render_pipeline_create(
		shaders[item.shader],
		target.format,
		formats[item.shader].id,
		prim,
		raster,
		quality,
		depth,
		_blend_mode(item.mode)
	)
	pipelines[key] = _hold(program)
	return program


func _vertex_array(shape: Dictionary, program: String) -> RID:
	if shape.arrays.has(program):
		return shape.arrays[program]
	var layout: Dictionary = formats[program]
	var count := int(shape.count)
	for attribute in layout.attributes:
		if not attribute.instance:
			count = int(shape.lengths[int(attribute.binding)] / attribute.stride)
			break
	var array := _hold(rd.vertex_array_create(count, layout.id, shape.buffers))
	shape.arrays[program] = array
	return array


func _draw_mesh(commands: int, item: Dictionary) -> void:
	for shape in geometries[item.mesh]:
		var amount := int(item.count) if item.count != null else int(shape.instances)
		if not shape.buffers.is_empty():
			rd.draw_list_bind_vertex_array(commands, _vertex_array(shape, item.shader))
		if shape.indexed:
			rd.draw_list_bind_index_array(commands, shape.indices)
		var vertices := int(shape.count) if shape.buffers.is_empty() and not shape.indexed else 0
		rd.draw_list_draw(commands, shape.indexed, amount, vertices)


func paint(plan: Dictionary, data: PackedByteArray) -> void:
	_prepare_targets(plan.passes)
	_upload(data, int(plan.draws))
	var index := 0
	for spec in plan.passes:
		var target: Dictionary = targets[_target_key(spec.name, spec.panel)]
		var clear := RenderingDevice.DRAW_CLEAR_COLOR_0
		if spec.depth:
			clear |= RenderingDevice.DRAW_CLEAR_DEPTH
		var commands := rd.draw_list_begin(
			target.framebuffer, clear, PackedColorArray([Color(0, 0, 0, 0)])
		)
		var prior := ""
		for item in spec.draws:
			rd.draw_list_bind_render_pipeline(commands, _pipeline(item, spec, target))
			rd.draw_list_bind_uniform_set(commands, _parameter_set(item.shader, index), 0)
			if item.shader != prior and not sources[item.shader].is_empty():
				rd.draw_list_bind_uniform_set(commands, _images(item.shader, spec.panel), 1)
			_draw_mesh(commands, item)
			index += 1
			prior = item.shader
		rd.draw_list_end()
		if target.samples > 1:
			rd.texture_resolve_multisample(target.draw, target.base)
		_downsample(target.chain)


func capture(panel: int) -> Image:
	var target: Dictionary = targets[_target_key("output", panel)]
	var pixels := rd.texture_get_data(target.texture, 0)
	var image := Image.create_from_data(
		target.size.x, target.size.y, false, Image.FORMAT_RGBA8, pixels
	)
	image.flip_y()
	return image
