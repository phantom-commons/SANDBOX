class_name SeedGenerator
extends RefCounted

## Deterministic world seeds: the same seed text always produces the same
## layout. The mulberry32 core is adapted from
## Godot/Umbral/client/sim/worldgen.gd (UmbralWorldgen), including the
## explicit 32-bit masking, because JS/GDScript integer widths differ.
## The pillar rule mirrors Umbral's generate_pillars for a 20x15 room.

const ROOM_W := 20
const ROOM_H := 15
const ROOM_SPAWN := Vector2i(1, 7)


class Mulberry32:
	extends RefCounted

	var state: int

	func _init(seed_value: int) -> void:
		state = seed_value & 0xFFFFFFFF

	func next_float() -> float:
		state = (state + 0x6D2B79F5) & 0xFFFFFFFF
		var t := state
		t = _imul32(t ^ (t >> 15), t | 1)
		t = (t ^ (t + _imul32(t ^ (t >> 7), t | 61))) & 0xFFFFFFFF
		var mixed := (t ^ (t >> 14)) & 0xFFFFFFFF
		return float(mixed) / 4294967296.0

	func next_int(max_exclusive: int) -> int:
		return int(floor(next_float() * float(max_exclusive)))

	func _imul32(a: int, b: int) -> int:
		return (a * b) & 0xFFFFFFFF


static func mulberry32(seed_value: int) -> Mulberry32:
	return Mulberry32.new(seed_value)


## Accepts 8- or 16-digit hex seeds (case-insensitive).
static func is_seed_hex(value: String) -> bool:
	var text := value.strip_edges()
	if text.length() != 8 and text.length() != 16:
		return false
	for i in range(text.length()):
		var c := text.unicode_at(i)
		if not ((c >= 48 and c <= 57) or (c >= 65 and c <= 70) or (c >= 97 and c <= 102)):
			return false
	return true


## Any readable text becomes a stable 16-digit hex seed (FNV-1a, 32-bit x2).
## A value that already is a hex seed is normalised to lowercase 16 digits.
static func seed_from_text(text: String) -> String:
	var normalized := text.strip_edges().to_lower()
	if normalized.is_empty():
		normalized = "night-forest"
	if is_seed_hex(normalized):
		return normalized + "00000000" if normalized.length() == 8 else normalized

	var h1 := 0x811C9DC5
	var h2 := 0x01000193 ^ 0x5A17
	for i in range(normalized.length()):
		var c := normalized.unicode_at(i)
		h1 = _imul32(h1 ^ c, 0x01000193)
		h2 = _imul32(h2 ^ (c + i * 31), 0x01000193)
	h1 = _imul32(h1 ^ normalized.length(), 0x01000193)
	h2 = _imul32(h2 ^ (normalized.length() * 131), 0x01000193)
	return "%08x%08x" % [h1, h2]


static func random_seed() -> String:
	var rng := RandomNumberGenerator.new()
	rng.randomize()
	var a := (rng.randi() ^ int(Time.get_unix_time_from_system())) & 0xFFFFFFFF
	var b := (rng.randi() ^ (Time.get_ticks_usec() & 0xFFFFFFFF)) & 0xFFFFFFFF
	return "%08x%08x" % [a, b]


static func seed_to_int(seed_hex: String) -> int:
	var text := seed_from_text(seed_hex)
	var a := text.substr(0, 8).hex_to_int()
	var b := text.substr(8, 8).hex_to_int()
	return (a ^ b) & 0xFFFFFFFF


## Deterministic ring positions around a centre, honouring a minimum
## separation. Used by the Construct room to scatter props from a seed.
static func scatter_positions(
		seed_hex: String, count: int, radius_min: float, radius_max: float,
		min_separation: float = 1.2) -> Array:
	var rng := mulberry32(seed_to_int(seed_hex))
	var points: Array = []
	var tries := 0
	while tries < count * 60 and points.size() < count:
		tries += 1
		var angle := rng.next_float() * TAU
		var radius := lerpf(radius_min, radius_max, rng.next_float())
		var candidate := Vector3(cos(angle) * radius, 0.0, sin(angle) * radius)
		var too_close := false
		for point in points:
			if candidate.distance_to(point) < min_separation:
				too_close = true
				break
		if not too_close:
			points.append(candidate)
	return points


## Room pillars for the 20x15 preview grid. Same placement rules as Umbral:
## never near spawn, never in the door corridor, never adjacent.
static func generate_pillars(seed_hex: String) -> Array:
	var rng := mulberry32(seed_to_int(seed_hex))
	var want := 5 + int(floor(rng.next_float() * 4.0))
	var out: Array = []
	var tries := 0
	while tries < 200 and out.size() < want:
		tries += 1
		var cell := Vector2i(1 + rng.next_int(ROOM_W - 2), 1 + rng.next_int(ROOM_H - 2))
		if _chebyshev(cell, ROOM_SPAWN) <= 2:
			continue
		if cell.x >= ROOM_W - 3 and cell.y >= 5 and cell.y <= 9:
			continue
		var too_close := false
		for other in out:
			if _chebyshev(other, cell) < 2:
				too_close = true
				break
		if not too_close:
			out.append(cell)
	return out


static func _imul32(a: int, b: int) -> int:
	return (a * b) & 0xFFFFFFFF


static func _chebyshev(a: Vector2i, b: Vector2i) -> int:
	return maxi(absi(a.x - b.x), absi(a.y - b.y))
