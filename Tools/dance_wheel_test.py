"""Exercise four pages and an expanded game catalog without opening a viewport."""
import json
import sys
from dance_catalog import BASE_PATHS
from drgkit.bp.dsl import cls, write_spec
from drgkit.mod import current

def array(values):
    return "(" + ",".join('"%s"' % v for v in values) + ")"

mod = current()
paths = ["NewDance"] + list(BASE_PATHS)
labels = ["NewDance"] + ["Move%d" % i for i in range(24)]
steps = [
    {"spawn": cls(mod.game_path + mod.prefix + "Mod"), "as": "mod"},
    {"get": "mod.Settings", "as": "settings"},
    {"print": "settings", "fields": ["OpenKey"]},
    {"props": "mod", "values": {"CatPaths": array(paths), "CatLabels": array(labels), "Page": "3"}},
    {"call": "mod.BuildDefaults"},
    {"props": "settings", "values": {"Dances": array([BASE_PATHS[14]])}},
    {"call": "mod.FixSlots"},
    {"call": "mod.ShowPage", "args": {"Dir": "0"}},
    {"print": "mod", "fields": ["TLabels"]},
    {"props": "mod", "values": {"Page": "0"}},
    {"call": "mod.ShowPage", "args": {"Dir": "0"}},
    {"find": cls(mod.game_path + mod.prefix + "Mod"), "as": "first"},
    {"print": "first", "fields": ["TLabels"]},
]
expect = [
    {"line": "TEST settings.OpenKey = ", "equals": "LeftAlt"},
    {"line": "TEST mod.TLabels = ", "equals": array(["NewDance"] + ["-"] * 7)},
    {"line": "TEST first.TLabels = ", "equals": array(["Move14"] + labels[2:9])},
]
write_spec([{"kind": "worldtest", "steps": steps}], sys.argv[1])
with open(sys.argv[1]+".expect.json","w",encoding="utf-8") as file:
    json.dump(expect,file)
