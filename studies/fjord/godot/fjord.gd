extends TextureRect

const Canvas = preload("res://canvas.gd")
const EPOCH = 1767225600.0
const HEADER = (
	"frame,world_s,elapsed_ms,interval_ms,work_ms,plan_ms,"
	+ "submit_ms,gpu_ms,paths,draws,buffer_w,buffer_h"
)
var flight := FjordFlight.new()
var canvas: Canvas
var device: RenderingDevice
var texture_limit: int

var cues := {KEY_0: ""}
var live := false
var measuring := false
var held := false
var base := 0.0
var started := 0
var direction := {"cue": "", "locked": false, "natural": false, "gentle": false, "dim": false}
var surface := Texture2DRD.new()


func _ready() -> void:
	set_process(false)
	var opened := Time.get_ticks_usec()
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		push_error("Pass the Fjord pack after --")
		get_tree().quit(2)
		return
	var raw := flight.open_pack(args[0])
	if raw.is_empty():
		get_tree().quit(1)
		return
	var info: Dictionary = JSON.parse_string(raw)
	for key in info.cues:
		cues[key.to_upper().unicode_at(0)] = info.cues[key]
	live = args.size() == 1 or args[1].begins_with("--")
	device = (
		RenderingServer.get_rendering_device()
		if live
		else RenderingServer.create_local_rendering_device()
	)
	if device == null or not RenderingServer.is_on_render_thread():
		push_error("Run with Vulkan and --render-thread safe")
		get_tree().quit(1)
		return
	texture_limit = device.limit_get(RenderingDevice.LIMIT_MAX_TEXTURE_SIZE_2D)
	if texture_limit < 8192:
		push_error("The Fjord needs 8192-pixel textures")
		if not live:
			device.free()
		get_tree().quit(1)
		return
	canvas = Canvas.new(device, not live)
	canvas.prepare(flight, info)
	print("loaded_ms=", (Time.get_ticks_usec() - opened) / 1000.0, " ", info.hash)
	if live:
		begin_flight(args)
		return
	var jobs = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	var passed := jobs is Array
	if passed:
		for job in jobs:
			if not run(job):
				passed = false
				break
	canvas.clear()
	canvas = null
	device.free()
	if passed:
		print("completed ", jobs.size())
	get_tree().quit(0 if passed else 1)


func playback_options(args: PackedStringArray) -> Dictionary:
	var choices := {}
	for arg in args.slice(1):
		var parts := arg.trim_prefix("--").split("=", true, 1)
		var key := parts[0]
		if not arg.begins_with("--") or choices.has(key):
			return {}
		match key:
			"cue", "feedback":
				if parts.size() != 2 or (key == "feedback" and parts[1].is_empty()):
					return {}
				choices[key] = parts[1]
			"at", "moment":
				var valid := parts.size() == 2 and parts[1].is_valid_float()
				var seconds := parts[1].to_float() if valid else NAN
				if not is_finite(seconds) or absf(seconds) >= 1e10:
					return {}
				choices[key] = seconds
			"paused", "locked", "dim", "gentle", "natural":
				if parts.size() != 1:
					return {}
				choices[key] = true
			_:
				return {}
	choices.get_or_add("cue", "")
	return choices


func begin_flight(args: PackedStringArray) -> void:
	print("prepared pipelines=", canvas.pipelines.size())
	var choices := playback_options(args)
	if choices.is_empty() or not cues.values().has(choices.cue):
		push_error("Invalid Fjord playback options")
		get_tree().quit(2)
		return
	if choices.has("feedback"):
		measuring = flight.observe_window(choices.feedback)
		if not measuring:
			get_tree().quit(1)
			return
	flip_v = true
	texture = surface
	for flag in ["locked", "natural", "dim", "gentle"]:
		direction[flag] = choices.has(flag)
	choose(choices.cue, choices)
	get_viewport().size_changed.connect(wake)
	set_process(true)


func wake() -> void:
	set_process(true)


func _exit_tree() -> void:
	if measuring and not flight.finish_window():
		push_error("Could not finish the presentation record")
	if live and canvas != null:
		print("exit pipelines=", canvas.pipelines.size())
		surface.texture_rd_rid = RID()
		texture = null
		canvas.clear()


func choose(cue: String, choices: Dictionary = {}) -> void:
	direction.cue = cue
	direction.erase("moment")
	if choices.has("moment"):
		direction.moment = choices.moment
	elif cue == "":
		direction.moment = (Time.get_unix_time_from_system() - EPOCH) * live_rate()
	base = choices.get("at", 0.0)
	started = Time.get_ticks_usec()
	held = choices.has("paused")
	refresh()


func live_rate() -> float:
	return 0.48 if direction.gentle else 1.0


func current() -> float:
	if held:
		return base
	return base + live_rate() * (Time.get_ticks_usec() - started) / 1e6


func refresh() -> void:
	var pixels := get_viewport().get_visible_rect().size
	direction.width = int(pixels.x)
	direction.height = int(pixels.y)
	if direction.width < 1 or direction.height < 1:
		return
	var controls: Dictionary = defaults(direction)
	if not flight.direct(JSON.stringify(controls, "", true, true)):
		get_tree().quit(1)


func _process(_delta: float) -> void:
	if not live or not is_visible_in_tree() or get_window().mode == Window.MODE_MINIMIZED:
		return
	var pixels := get_viewport().get_visible_rect().size
	if pixels.x < 1 or pixels.y < 1:
		return
	if pixels.x != direction.width or pixels.y != direction.height:
		surface.texture_rd_rid = RID()
		refresh()
	var at := current()
	var plan: Dictionary = JSON.parse_string(flight.sample(at))
	canvas.paint(plan, flight.uniforms())
	var image: RID = canvas.targets["output/0"].texture
	if surface.texture_rd_rid != image:
		surface.texture_rd_rid = image
		print("live ", pixels, " ", int(plan.paths))
	if measuring and not flight.mark_frame(at, int(plan.paths)):
		get_tree().quit(1)
		return
	if held:
		set_process(false)


func _unhandled_key_input(event: InputEvent) -> void:
	if not live or not event is InputEventKey or event.echo or not event.pressed:
		return
	if event.keycode == KEY_ESCAPE:
		get_tree().quit()
	elif cues.has(event.keycode):
		choose(cues[event.keycode])
	elif event.keycode in [KEY_SPACE, KEY_C, KEY_M, KEY_N, KEY_D]:
		base = current()
		started = Time.get_ticks_usec()
		if event.keycode == KEY_SPACE:
			held = not held
		else:
			var key = {KEY_C: "locked", KEY_M: "gentle", KEY_N: "natural", KEY_D: "dim"}[
				event.keycode
			]
			direction[key] = not direction[key]
			refresh()
	set_process(true)


func defaults(job: Dictionary) -> Dictionary:
	var request := {
		"width": 1920,
		"height": 1080,
		"cue": "gathering",
		"seed": 9801,
		"locked": false,
		"natural": false,
		"dim": false,
		"gentle": false,
		"panels": [],
		"samples": 4,
		"at": 0,
		"frames": 1,
		"fps": 60.0,
		"warmup": 0
	}
	request.merge(job, true)
	request.limit = texture_limit
	for key in ["width", "height", "samples", "seed"]:
		request[key] = int(request[key])
	for panel in request.panels:
		for i in panel.size():
			panel[i] = int(panel[i])
	if request.get("portrait_area") is Array:
		for i in request.portrait_area.size():
			request.portrait_area[i] = int(request.portrait_area[i])
	return request


func run(job: Dictionary) -> bool:
	var request := defaults(job)
	if not flight.direct(JSON.stringify(request)):
		return false
	var first := Time.get_ticks_usec()
	var origin := first
	var last := first
	var next := float(first)
	var cap := float(request.fps)
	var count := int(request.frames)
	if cap <= 0.0 or cap > 360 or count < 1 or int(request.warmup) < 0:
		return false
	var warm := int(request.warmup)
	var file: FileAccess
	var video: FileAccess
	if job.has("raw"):
		video = FileAccess.open(job.raw, FileAccess.WRITE)
	if job.has("csv"):
		file = FileAccess.open(job.csv, FileAccess.WRITE)
	if (job.has("csv") and not file) or (job.has("raw") and not video):
		return false
	if file:
		file.store_line(HEADER)
	for frame in range(-warm, count):
		if frame == 0:
			origin = Time.get_ticks_usec()
			last = origin
			next = origin
		if job.get("paced", false):
			var delay := int(next) - Time.get_ticks_usec()
			if delay > 0:
				OS.delay_usec(delay)
		var start := Time.get_ticks_usec()
		var period := 1e6 / cap
		next = float(start) + period if start >= next + 2.0 * period else next + period
		var elapsed := float(frame if frame >= 0 else frame + warm) / cap
		var at := float(request.at) + elapsed * (0.48 if request.gentle else 1.0)
		var packet := flight.sample(at)
		if packet.is_empty():
			return false
		var plan: Dictionary = JSON.parse_string(packet)
		var planned := Time.get_ticks_usec()
		device.capture_timestamp("begin")
		canvas.paint(plan, flight.uniforms())
		device.capture_timestamp("end")
		device.submit()
		var submitted := Time.get_ticks_usec()
		device.sync()
		var end := Time.get_ticks_usec()
		var gpu := -1.0
		var n := device.get_captured_timestamps_count()
		if n >= 2:
			gpu = (
				(
					device.get_captured_timestamp_gpu_time(n - 1)
					- device.get_captured_timestamp_gpu_time(n - 2)
				)
				/ 1e6
			)
		if frame >= 0 and file:
			file.store_line(
				(
					"%d,%.7f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%d,%d,%d,%d"
					% [
						frame,
						flight.moment() + at,
						(end - origin) / 1000.0,
						(end - last) / 1000.0,
						(end - start) / 1000.0,
						(planned - start) / 1000.0,
						(submitted - planned) / 1000.0,
						gpu,
						plan.paths,
						plan.draws,
						plan.buffer[0],
						plan.buffer[1]
					]
				)
			)
		if frame == -warm or frame == 0:
			print(
				"frame=",
				frame,
				" work_ms=",
				(end - start) / 1000.0,
				" elapsed_ms=",
				(end - first) / 1000.0
			)
		if file and frame >= 0 and frame % 300 == 0:
			file.flush()
		if frame == count - 1:
			print(
				"rendered ",
				request.cue,
				" ",
				int(plan.paths),
				" ",
				n,
				" timestamps ",
				gpu,
				" ms work_ms=",
				(end - start) / 1000.0
			)
		if video and frame >= 0:
			video.store_buffer(capture(request).get_data())
		if job.has("png") and frame == count - 1:
			var image := capture(request)
			var result := image.save_png(job.png)
			if result != OK:
				return false
		last = end
	if file:
		file.close()
	if video:
		video.close()
	return true


func capture(request: Dictionary) -> Image:
	if request.panels.is_empty():
		return canvas.capture(0)
	var result := Image.create_empty(request.width, request.height, false, Image.FORMAT_RGBA8)
	result.fill(Color.BLACK)
	for i in request.panels.size():
		var image := canvas.capture(i)
		var rect = request.panels[i]
		result.blit_rect(image, Rect2i(Vector2i.ZERO, image.get_size()), Vector2i(rect[0], rect[1]))
	return result
