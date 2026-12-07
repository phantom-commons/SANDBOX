extends SceneTree
## Headless gameplay smoke test.
## Run: godot --headless --path <project> --script res://tests/smoke_test.gd

var failures := 0


func check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		failures += 1


func frames(n: int) -> void:
	for i in n:
		await physics_frame


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var world = load("res://scenes/main.tscn").instantiate()
	root.add_child(world)
	await frames(120)
	var p = world.player
	var game = root.get_node("Game")
	check(p.is_on_floor(), "player lands on plateau (y=%.2f)" % p.global_position.y)
	check(absf(p.global_position.y - Island.PLATEAU_HEIGHT) < 0.5, "plateau height")
	check(game.gravity_at(0.0) > game.gravity_at(1500.0) * 2.0, "gravity weakens with altitude (%.2f -> %.2f)" % [game.gravity_at(0.0), game.gravity_at(1500.0)])
	check(game.air_density_at(1500.0) < 0.1, "air thins toward space")

	check(p.inventory.add("torch", 3) == 3, "add torches")
	check(p.inventory.add("rock", 30) < 30, "weight limit caps rocks (%.1f kg)" % p.inventory.total_weight())
	check(p.load_factor() < 1.0, "heavy load slows player (x%.2f)" % p.load_factor())

	var crate = world.spawn_prop("crate", Vector3(0, 3, -300))
	var anvil = world.spawn_prop("anvil", Vector3(2, 3, -300))
	var logp = world.spawn_item("log", 1, Vector3(4, 3, -300))
	await frames(600)
	check(absf(crate.global_position.y) < 0.6, "crate floats (y=%.2f)" % crate.global_position.y)
	check(absf(logp.global_position.y) < 0.6, "log floats (y=%.2f)" % logp.global_position.y)
	check(anvil.global_position.y < -3.0, "anvil sinks (y=%.2f)" % anvil.global_position.y)

	p.inventory = Inventory.new()
	p.inventory.changed.connect(p._refresh_hand)
	p.global_position = Vector3(0, -3, -330)
	p.velocity = Vector3.ZERO
	await frames(400)
	check(p.global_position.y > -1.8 and p.global_position.y < 0.5, "player floats at surface (y=%.2f)" % p.global_position.y)

	p.global_position = Vector3(0, 1200, -330)
	p.velocity = Vector3.ZERO
	await frames(60)
	check(absf(p.velocity.y) < 4.0, "slow fall in thin gravity (vy=%.2f after 1s)" % p.velocity.y)

	world.spawn_torch(Vector3(0, Island.PLATEAU_HEIGHT, 5))
	check(world.get_children().filter(func(c): return c is PlacedTorch).size() >= 5, "torches placed")
	print("SMOKE ", "OK" if failures == 0 else "FAILED (%d)" % failures)
	quit(failures)
