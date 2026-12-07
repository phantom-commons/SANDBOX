class_name Inventory
extends RefCounted
## Hotbar inventory with stacks and a carry-weight limit.

signal changed

const SLOT_COUNT := 6
const MAX_WEIGHT := 45.0

var slots: Array[Dictionary] = []
var selected := 0


func _init() -> void:
	for i in SLOT_COUNT:
		slots.append({})


func total_weight() -> float:
	var w := 0.0
	for s in slots:
		if not s.is_empty():
			w += ItemDB.weight(s["id"]) * int(s["count"])
	return w


func count_of(id: String) -> int:
	var n := 0
	for s in slots:
		if not s.is_empty() and s["id"] == id:
			n += int(s["count"])
	return n


func has(id: String) -> bool:
	return count_of(id) > 0


func selected_id() -> String:
	var s: Dictionary = slots[selected]
	return "" if s.is_empty() else String(s["id"])


## Adds up to count items; returns how many fit (weight and slot limits).
func add(id: String, count := 1) -> int:
	if not ItemDB.exists(id):
		return 0
	var by_weight := int(floor((MAX_WEIGHT - total_weight()) / ItemDB.weight(id) + 0.0001))
	var remaining := mini(count, by_weight)
	var added := 0
	for s in slots:
		if remaining <= 0:
			break
		if not s.is_empty() and s["id"] == id and int(s["count"]) < ItemDB.stack(id):
			var n := mini(remaining, ItemDB.stack(id) - int(s["count"]))
			s["count"] = int(s["count"]) + n
			remaining -= n
			added += n
	for i in SLOT_COUNT:
		if remaining <= 0:
			break
		if slots[i].is_empty():
			var n := mini(remaining, ItemDB.stack(id))
			slots[i] = {"id": id, "count": n}
			remaining -= n
			added += n
	if added > 0:
		changed.emit()
	return added


## Removes one item from the selected slot; returns its id or "".
func take_selected() -> String:
	var id := selected_id()
	if id.is_empty():
		return ""
	var s: Dictionary = slots[selected]
	s["count"] = int(s["count"]) - 1
	if int(s["count"]) <= 0:
		slots[selected] = {}
	changed.emit()
	return id


func select(index: int) -> void:
	selected = clampi(index, 0, SLOT_COUNT - 1)
	changed.emit()


func cycle(direction: int) -> void:
	select(posmod(selected + direction, SLOT_COUNT))
