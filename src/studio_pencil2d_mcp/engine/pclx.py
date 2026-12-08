"""
High-speed Pencil2D (.pclx) reader/writer using ZIP_STORED (no redundant
re-compression of PNGs) and SHA-256 content-hash deduplication across frames.
"""

import hashlib
import os
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Optional, Tuple, Union


class Pencil2DProject:
    """In-memory representation and fast serializer for Pencil2D (.pclx) archives."""

    def __init__(self, width: int = 1920, height: int = 1080, fps: int = 24):
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.current_frame = 1
        self.mark_in = 1
        self.mark_out = 24
        self.is_loop = True
        self.palette: List[Dict[str, Any]] = [
            {"name": "Warm Brown Ink", "red": 66, "green": 41, "blue": 31, "alpha": 255},
            {"name": "White", "red": 255, "green": 255, "blue": 255, "alpha": 255},
        ]
        self.layers: List[Dict[str, Any]] = [
            {"id": 1, "name": "Bitmap Layer", "type": 1, "visible": True, "frames": {}},
            {
                "id": 2,
                "name": "Camera Layer",
                "type": 5,
                "visible": True,
                "width": self.width,
                "height": self.height,
                "frames": {1: {"r": 0.0, "s": 1.0, "dx": 0.0, "dy": 0.0}},
            },
        ]
        self.next_layer_id = 3

    @classmethod
    def create(
        cls,
        file_path: Optional[str] = None,
        width: int = 1920,
        height: int = 1080,
        fps: int = 24,
        layer_names: Optional[List[str]] = None,
    ) -> "Pencil2DProject":
        proj = cls(width=width, height=height, fps=fps)
        if layer_names:
            proj.layers = [l for l in proj.layers if l["type"] == 5]
            for lname in reversed(layer_names):
                proj.add_bitmap_layer(lname)
        if file_path:
            proj.save(file_path)
        return proj

    @classmethod
    def load(cls, file_path: str) -> "Pencil2DProject":
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Pencil2D project not found: {file_path}")

        proj = cls()
        proj.layers = []
        with zipfile.ZipFile(file_path, "r") as zf:
            root = ET.fromstring(zf.read("main.xml"))
            projdata = root.find("projectdata")
            if projdata is not None:
                for tag, attr in (
                    ("fps", "fps"),
                    ("currentFrame", "current_frame"),
                    ("markInFrame", "mark_in"),
                    ("markOutFrame", "mark_out"),
                ):
                    el = projdata.find(tag)
                    if el is not None and "value" in el.attrib:
                        setattr(proj, attr, int(el.attrib["value"]))

            try:
                pal_root = ET.fromstring(zf.read("data/palette.xml"))
                proj.palette = [
                    {
                        "name": c.attrib.get("name", "Color"),
                        "red": int(c.attrib.get("red", 0)),
                        "green": int(c.attrib.get("green", 0)),
                        "blue": int(c.attrib.get("blue", 0)),
                        "alpha": int(c.attrib.get("alpha", 255)),
                    }
                    for c in pal_root.findall("Color")
                ]
            except KeyError:
                pass

            obj_el = root.find("object")
            max_id = 0
            if obj_el is not None:
                for layer_el in obj_el.findall("layer"):
                    lid = int(layer_el.attrib.get("id", 1))
                    max_id = max(max_id, lid)
                    ltype = int(layer_el.attrib.get("type", 1))
                    lname = layer_el.attrib.get("name", f"Layer {lid}")
                    lvis = bool(int(layer_el.attrib.get("visibility", 1)))
                    ldict: Dict[str, Any] = {
                        "id": lid,
                        "name": lname,
                        "type": ltype,
                        "visible": lvis,
                        "frames": {},
                    }
                    if ltype == 5:
                        w = int(layer_el.attrib.get("width", proj.width))
                        h = int(layer_el.attrib.get("height", proj.height))
                        ldict["width"] = w
                        ldict["height"] = h
                        proj.width = w
                        proj.height = h
                        for c_el in layer_el.findall("camera"):
                            f_idx = int(c_el.attrib.get("frame", 1))
                            ldict["frames"][f_idx] = {
                                "r": float(c_el.attrib.get("r", 0.0)),
                                "s": float(c_el.attrib.get("s", 1.0)),
                                "dx": float(c_el.attrib.get("dx", 0.0)),
                                "dy": float(c_el.attrib.get("dy", 0.0)),
                            }
                    elif ltype == 1:
                        for img_el in layer_el.findall("image"):
                            f_idx = int(img_el.attrib.get("frame", 1))
                            src = img_el.attrib.get("src", "")
                            img_bytes = b""
                            if src:
                                try:
                                    img_bytes = zf.read(f"data/{src}")
                                except KeyError:
                                    pass
                            ldict["frames"][f_idx] = {
                                "src": src,
                                "bytes": img_bytes,
                                "top_left_x": int(img_el.attrib.get("topLeftX", -proj.width // 2)),
                                "top_left_y": int(img_el.attrib.get("topLeftY", -proj.height // 2)),
                                "opacity": float(img_el.attrib.get("opacity", 1.0)),
                            }
                    proj.layers.append(ldict)
            proj.next_layer_id = max_id + 1
        return proj

    def save(self, file_path: str, deduplicate: bool = True):
        """Write .pclx using ZIP_STORED (zero redundant zlib overhead on PNGs)."""
        os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)

        doc = ET.Element("document")
        projdata = ET.SubElement(doc, "projectdata")
        ET.SubElement(projdata, "currentFrame", {"value": str(self.current_frame)})
        ET.SubElement(projdata, "currentColor", {"r": "66", "g": "41", "b": "31", "a": "255"})
        ET.SubElement(projdata, "currentLayer", {"value": "1"})
        ET.SubElement(projdata, "currentView", {"m11": "1", "m12": "0", "m21": "0", "m22": "1", "dx": "0", "dy": "0"})
        ET.SubElement(projdata, "fps", {"value": str(self.fps)})
        ET.SubElement(projdata, "isLoop", {"value": "true" if self.is_loop else "false"})
        ET.SubElement(projdata, "isRangedPlayback", {"value": "false"})
        ET.SubElement(projdata, "markInFrame", {"value": str(self.mark_in)})

        max_f = max([max(l["frames"].keys()) for l in self.layers if l["frames"]] or [1])
        ET.SubElement(projdata, "markOutFrame", {"value": str(max(max_f, self.mark_out))})

        obj_el = ET.SubElement(doc, "object")
        file_assets: Dict[str, bytes] = {}
        hash_to_src: Dict[str, str] = {}

        for l in self.layers:
            layer_attrib = {
                "id": str(l["id"]),
                "name": str(l["name"]),
                "visibility": "1" if l.get("visible", True) else "0",
                "type": str(l["type"]),
            }
            if l["type"] == 5:
                layer_attrib["width"] = str(l.get("width", self.width))
                layer_attrib["height"] = str(l.get("height", self.height))
                l_el = ET.SubElement(obj_el, "layer", layer_attrib)
                for f_idx, cam in sorted(l["frames"].items()):
                    ET.SubElement(l_el, "camera", {
                        "frame": str(f_idx),
                        "r": str(cam.get("r", 0.0)),
                        "s": str(cam.get("s", 1.0)),
                        "dx": str(cam.get("dx", 0.0)),
                        "dy": str(cam.get("dy", 0.0)),
                    })
            elif l["type"] == 1:
                l_el = ET.SubElement(obj_el, "layer", layer_attrib)
                for f_idx, fdata in sorted(l["frames"].items()):
                    raw_bytes = fdata.get("bytes", b"")
                    if deduplicate and raw_bytes:
                        digest = hashlib.sha256(raw_bytes).hexdigest()[:16]
                        src_name = hash_to_src.get(digest)
                        if src_name is None:
                            src_name = f"asset_{digest}.png"
                            hash_to_src[digest] = src_name
                            file_assets[f"data/{src_name}"] = raw_bytes
                    else:
                        src_name = f"{l['id']:03d}.{f_idx:03d}.png"
                        if raw_bytes:
                            file_assets[f"data/{src_name}"] = raw_bytes

                    fdata["src"] = src_name
                    ET.SubElement(l_el, "image", {
                        "frame": str(f_idx),
                        "src": src_name,
                        "topLeftX": str(fdata.get("top_left_x", -self.width // 2)),
                        "topLeftY": str(fdata.get("top_left_y", -self.height // 2)),
                        "opacity": str(fdata.get("opacity", 1.0)),
                    })

        full_xml = b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE PencilDocument>\n' + ET.tostring(doc, encoding="utf-8")
        pal_el = ET.Element("palette")
        for col in self.palette:
            ET.SubElement(pal_el, "Color", {
                "name": col["name"],
                "red": str(col["red"]),
                "green": str(col["green"]),
                "blue": str(col["blue"]),
                "alpha": str(col["alpha"]),
            })
        file_assets["data/palette.xml"] = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(pal_el, encoding="utf-8")

        with zipfile.ZipFile(file_path, "w", compression=zipfile.ZIP_STORED) as zf:
            zf.writestr("main.xml", full_xml)
            for path, data in file_assets.items():
                zf.writestr(path, data)

    def add_bitmap_layer(self, name: str = "Bitmap Layer") -> int:
        lid = self.next_layer_id
        self.next_layer_id += 1
        self.layers.insert(0, {"id": lid, "name": name, "type": 1, "visible": True, "frames": {}})
        return lid

    def add_frame_bytes(
        self,
        layer_name_or_id: Union[str, int],
        frame_num: int,
        png_bytes: bytes,
        top_left_x: Optional[int] = None,
        top_left_y: Optional[int] = None,
        opacity: float = 1.0,
        auto_create_layer: bool = True,
    ):
        target = None
        for l in self.layers:
            if l["type"] == 1:
                if l["id"] == layer_name_or_id or str(l["name"]).lower() == str(layer_name_or_id).lower():
                    target = l
                    break
        if target is None and isinstance(layer_name_or_id, str) and auto_create_layer:
            lid = self.add_bitmap_layer(layer_name_or_id)
            target = next(l for l in self.layers if l["id"] == lid)
        if target is None:
            raise ValueError(f"Bitmap layer not found: {layer_name_or_id}")

        target["frames"][int(frame_num)] = {
            "bytes": png_bytes,
            "top_left_x": int(-self.width // 2 if top_left_x is None else top_left_x),
            "top_left_y": int(-self.height // 2 if top_left_y is None else top_left_y),
            "opacity": float(opacity),
        }

    def set_camera(self, frame_num: int, dx: float = 0.0, dy: float = 0.0, scale: float = 1.0, rotation: float = 0.0):
        cam = next((l for l in self.layers if l["type"] == 5), None)
        if cam is None:
            lid = self.next_layer_id
            self.next_layer_id += 1
            cam = {"id": lid, "name": "Camera Layer", "type": 5, "visible": True,
                   "width": self.width, "height": self.height, "frames": {}}
            self.layers.append(cam)
        cam["frames"][int(frame_num)] = {"dx": float(dx), "dy": float(dy), "s": float(scale), "r": float(rotation)}

    def manage_palette(self, name: str, red: int, green: int, blue: int, alpha: int = 255):
        for c in self.palette:
            if c["name"].lower() == name.lower():
                c.update({"red": red, "green": green, "blue": blue, "alpha": alpha})
                return
        self.palette.append({"name": name, "red": red, "green": green, "blue": blue, "alpha": alpha})

    def inspect_summary(self) -> Dict[str, Any]:
        layers_out = []
        total_kf = 0
        max_f = 1
        for l in self.layers:
            fkeys = sorted(l["frames"].keys())
            total_kf += len(fkeys)
            if fkeys:
                max_f = max(max_f, max(fkeys))
            layers_out.append({
                "id": l["id"],
                "name": l["name"],
                "type": {1: "Bitmap", 2: "Vector", 4: "Sound", 5: "Camera"}.get(l["type"], "Unknown"),
                "visible": l.get("visible", True),
                "frame_count": len(fkeys),
                "frames": fkeys,
            })
        return {
            "resolution": f"{self.width}x{self.height}",
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "total_layers": len(self.layers),
            "total_keyframes": total_kf,
            "max_frame": max_f,
            "layers": layers_out,
            "palette_colors_count": len(self.palette),
        }

    def validate(self) -> Dict[str, Any]:
        issues: List[str] = []
        warnings: List[str] = []
        if not self.layers:
            issues.append("Project contains no layers.")
        b_layers = [l for l in self.layers if l["type"] == 1]
        if not b_layers:
            warnings.append("No bitmap layers present.")
        for l in b_layers:
            for f_idx, fd in l["frames"].items():
                if not fd.get("bytes"):
                    issues.append(f"Layer '{l['name']}' frame {f_idx} has empty image data.")
        return {
            "status": "valid" if not issues else "invalid",
            "is_valid": len(issues) == 0,
            "errors": issues,
            "warnings": warnings,
            "summary": self.inspect_summary(),
        }
