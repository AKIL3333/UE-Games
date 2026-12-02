extends Node
# mm_inapp_export.gd: batch export from inside the running Material Maker app, for machines where the
# --export-material command line crashes. Loaded as an autoload through override.cfg beside the executable:
#   [autoload]
#   mm_inapp_export="*/absolute/path/to/mm_inapp_export.gd"
# Does nothing unless MM_JOBS names a JSON file: [[ptex path, output prefix], ...]. For each job it loads the material
# in the main window, waits for it to render, calls the project's own export with the Unreal 5 profile, and at the end
# kills the app (its quit asks a question nobody can answer). Jobs whose <prefix>_albedo.png exists are skipped.
# Run it through mm_batch.sh. Remove the override.cfg entry to use the app normally again.

const PROFILE := "Unreal/Unreal Engine 5"

func _ready() -> void:
	var jobs_path := OS.get_environment("MM_JOBS")
	if jobs_path == "":
		return
	# run flat out: no vsync (a virtual monitor has no real refresh), no low-processor sleep
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	OS.low_processor_usage_mode = false
	Engine.max_fps = 0
	_dismiss_dialogs()
	_run(jobs_path)

func _dismiss_dialogs() -> void:
	# nobody is at this display: close any pop-up (missing resource, warnings) so loads and exports never wait on it
	while true:
		await get_tree().create_timer(1.0).timeout
		for w in get_tree().root.find_children("*", "AcceptDialog", true, false):
			if w.visible:
				printerr("MMEXPORT dismissed dialog: ", w.title, " ", w.dialog_text.substr(0, 120))
				w.hide()

func _find_main(n: Node) -> Node:
	if n.has_method("do_load_material") and n.has_method("get_current_project"):
		return n
	for c in n.get_children():
		var r := _find_main(c)
		if r != null:
			return r
	return null

func _run(jobs_path: String) -> void:
	var f := FileAccess.open(jobs_path, FileAccess.READ)
	var jobs = JSON.parse_string(f.get_as_text())
	var main: Node = null
	for i in 240:
		await get_tree().create_timer(0.5).timeout
		main = _find_main(get_tree().root)
		if main != null:
			break
	if main == null:
		printerr("MMEXPORT no main window")
		get_tree().quit(2)
		return
	await get_tree().create_timer(3.0).timeout
	printerr("MMEXPORT main window ready, jobs ", jobs.size())
	for job in jobs:
		if FileAccess.file_exists(job[1] + "_albedo.png"):
			continue
		OS.low_processor_usage_mode = false
		var ok: bool = main.do_load_material(job[0])
		await get_tree().create_timer(3.0).timeout
		var project = main.get_current_project()
		if not ok or project == null:
			printerr("MMEXPORT load failed ", job[0])
			continue
		await project.export_material(job[1], PROFILE)
		await get_tree().create_timer(1.0).timeout
		printerr("MMEXPORT exported ", job[1])
	printerr("MMEXPORT_DONE")
	OS.kill(OS.get_process_id())
