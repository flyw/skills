#!/usr/bin/env python3
"""Read a GLB 2.0 JSON chunk without decoding buffers or fetching resources."""

import argparse
from collections import Counter
import json
from pathlib import Path
import struct


def read_metadata(path):
    with path.open("rb") as stream:
        header = stream.read(20)
        if header.startswith(b"version https://git-"):
            raise ValueError("Git LFS pointer. Obtain the actual GLB before profiling.")
        if len(header) != 20:
            raise ValueError("truncated GLB header")
        magic, version, size, length, kind = struct.unpack("<4sIII4s", header)
        if magic != b"glTF" or version != 2 or kind != b"JSON":
            raise ValueError("expected a GLB 2.0 file with a JSON first chunk")
        if size != path.stat().st_size or length > size - 20 or length % 4:
            raise ValueError("invalid GLB file size or JSON chunk length")
        return json.loads(stream.read(length).decode("utf-8"))


def item(items, index):
    if type(index) is not int or not 0 <= index < len(items):
        raise ValueError(f"invalid glTF index {index!r}")
    return items[index]


def count(data, index):
    value = item(data["accessors"], index)["count"]
    if type(value) is not int or value < 0:
        raise ValueError("invalid accessor count")
    return value


def inventory(data, top):
    rows = []
    materials = data.get("materials", [])
    meshes = data.get("meshes", [])
    for mesh_id, mesh in enumerate(meshes):
        for part, primitive in enumerate(mesh["primitives"]):
            attrs = primitive["attributes"]
            vertices = count(data, attrs["POSITION"])
            n = count(data, primitive["indices"]) if "indices" in primitive else vertices
            mode = primitive.get("mode", 4)
            if mode not in range(7) or (mode == 4 and n % 3):
                raise ValueError(f"invalid topology in mesh {mesh_id}, primitive {part}")
            triangles = n // 3 if mode == 4 else max(n - 2, 0) if mode in (5, 6) else 0
            material_id = primitive.get("material")
            material = item(materials, material_id) if material_id is not None else {}
            rows.append({
                "mesh": mesh_id, "name": mesh.get("name", "")[:100], "primitive": part,
                "mode": mode, "vertices": vertices, "triangles": triangles,
                "morph_targets": len(primitive.get("targets", [])),
                "joint_attributes": "JOINTS_0" in attrs,
                "material": material_id, "double_sided": material.get("doubleSided", False),
                "alpha": material.get("alphaMode", "OPAQUE"),
            })
    rows.sort(key=lambda row: (row["triangles"], row["vertices"]), reverse=True)
    return {
        "mesh_definitions": len(meshes),
        "nodes_with_mesh": sum("mesh" in node for node in data.get("nodes", [])),
        "primitives": len(rows),
        "triangles": sum(row["triangles"] for row in rows),
        "vertices_by_primitive": sum(row["vertices"] for row in rows),
        "primitives_with_morphs": sum(row["morph_targets"] > 0 for row in rows),
        "max_morph_targets": max((row["morph_targets"] for row in rows), default=0),
        "joints_per_skin": [len(skin["joints"]) for skin in data.get("skins", [])],
        "animations": len(data.get("animations", [])),
        "materials": len(materials),
        "double_sided_materials": sum(m.get("doubleSided", False) for m in materials),
        "material_alpha_modes": Counter(m.get("alphaMode", "OPAQUE") for m in materials),
        "textures": len(data.get("textures", [])),
        "images": len(data.get("images", [])),
        "extensions_used": data.get("extensionsUsed", []),
        "largest_primitives": rows[:top],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--top", type=int, default=8, help="largest primitives to list (0 for totals only)")
    args = parser.parse_args()
    if args.top < 0:
        parser.error("--top must be non-negative")
    try:
        result = inventory(read_metadata(args.model), args.top)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(f"{args.model}: {exc}")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
