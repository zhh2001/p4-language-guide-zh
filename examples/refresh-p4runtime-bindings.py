"""Regenerate the installed P4Runtime message modules with protoc."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def collect_descriptors(descriptor, descriptors):
    if descriptor.name in descriptors:
        return
    descriptors[descriptor.name] = descriptor.serialized_pb
    for dependency in descriptor.dependencies:
        collect_descriptors(dependency, descriptors)


def main():
    if sys.prefix == sys.base_prefix:
        raise SystemExit("请在安装了 P4Runtime 的虚拟环境中运行此脚本。")

    os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
    from google.protobuf.descriptor_pb2 import FileDescriptorSet
    from p4.v1 import p4runtime_pb2

    destination = Path(p4runtime_pb2.__file__).resolve().parents[2]
    if not destination.is_relative_to(Path(sys.prefix).resolve()):
        raise SystemExit("P4Runtime 生成模块须安装在当前虚拟环境内。")

    descriptors = {}
    collect_descriptors(p4runtime_pb2.DESCRIPTOR, descriptors)
    descriptor_set = FileDescriptorSet()
    for data in descriptors.values():
        descriptor_set.file.add().ParseFromString(data)
    sources = [name for name in descriptors if name.startswith("p4/")]

    with TemporaryDirectory(dir=destination) as folder:
        stage = Path(folder)
        descriptor_file = stage / "p4runtime.pb"
        descriptor_file.write_bytes(descriptor_set.SerializeToString())
        subprocess.run([
            "protoc", f"--descriptor_set_in={descriptor_file}", f"--python_out={stage}", *sources,
        ], check=True)
        modules = [Path(name.removesuffix(".proto") + "_pb2.py") for name in sources]
        for module in modules:
            (stage / module).replace(destination / module)


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as error:
        raise SystemExit(f"找不到所需命令或文件 {error.filename}。") from None
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
