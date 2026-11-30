#!/usr/bin/env bash
# 编译 hello.p4

set -euo pipefail
[[ $# -le 1 ]] || { echo "用法：bash build.sh [输出目录]" >&2; exit 2; }
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
output_dir=${1:-$script_dir}
mkdir -p -- "$output_dir"

(
    if [[ $output_dir != /* ]]; then
        output_dir="$PWD/$output_dir"
    fi
    cd -- "$script_dir"
    # 用相对源码名，避免 BMv2 编译器将含空格的路径拆开传给预处理器。
    p4c-bm2-ss --std p4-16 --target bmv2 --arch v1model \
        -o "$output_dir/hello.json" \
        --p4runtime-files "$output_dir/hello.p4info.txtpb" \
        hello.p4
)

echo "已生成：$output_dir/hello.json、$output_dir/hello.p4info.txtpb"
