# AES-128 开源工具链

| 工具或输入 | 来源与锁定版本 | 用途 |
| --- | --- | --- |
| OpenCores AES 与双层 Nangate45 | [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D/tree/92420e3889216c65aa5518e9de7efc94f9776c81) | 公开 RTL、技术文件及分层流程 |
| ORFS-Research | [568eb04da9173695d6bfc1b10ba868e0b6b8a9fa](https://github.com/ieee-ceda-datc/ORFS-Research/tree/568eb04da9173695d6bfc1b10ba868e0b6b8a9fa) | TaiWei 流程依赖 |
| OpenROAD | [Ubuntu 22.04 官方发布构建](https://vaultlink.precisioninno.com/api/releases/26Q2-1164-g08f67ee5ec/openroad_26Q2-1164-g08f67ee5ec_amd64-ubuntu-22.04.deb)，[源码提交](https://github.com/The-OpenROAD-Project/OpenROAD/commit/08f67ee5ecd14db5a42be8c610bbfd1ccf079299) | 分层、逐层布局和双层 CTS |
| OpenROAD Research | [305d3ba2ddfd00591924cc586ad408179f566afe](https://github.com/ieee-ceda-datc/OpenROAD-Research/tree/305d3ba2ddfd00591924cc586ad408179f566afe) | 原生拥塞边数据、逐层布线、整栈 DRC、RC 提取和 STA |
| Yosys | [v0.50，b5170e1394f602c607e75bdbb1a2b637118f2086](https://github.com/YosysHQ/yosys/tree/b5170e1394f602c607e75bdbb1a2b637118f2086) | 综合和等价证明 |
| Verilator | [v5.052，ea338be98e1e838d3518809ce8899f85a009963c](https://github.com/verilator/verilator/tree/ea338be98e1e838d3518809ce8899f85a009963c) | RTL 和门级仿真、VCD |
| HotSpot | [Open3DBench 锁定源码](https://github.com/lamda-bbo/Open3DBench/tree/e6d23148beed101b7741960f8aa967544259b0df/OpenROAD-3D/flow/HotSpot) | 按研究用双层热模型求解 |

AES 源码自带 [OpenCores 许可](https://github.com/CODA-Team/TaiWei-Pin-3D/blob/92420e3889216c65aa5518e9de7efc94f9776c81/designs/src/aes/LICENSE)。双层技术文件自带 [Apache-2.0 许可](https://github.com/CODA-Team/TaiWei-Pin-3D/blob/92420e3889216c65aa5518e9de7efc94f9776c81/platforms/nangate45_3D/LICENSE)。运行器会核对传入的上游版本。公开包内归档的补丁和证据需要保留适用的上游版权声明。

在所选的工具源码目录内下载并锁定两个设计入口，随后将它们的绝对路径传给 `evaluate.py`。

```bash
git clone https://github.com/CODA-Team/TaiWei-Pin-3D.git
git -C TaiWei-Pin-3D checkout --detach 92420e3889216c65aa5518e9de7efc94f9776c81
git clone https://github.com/ieee-ceda-datc/ORFS-Research.git
git -C ORFS-Research checkout --detach 568eb04da9173695d6bfc1b10ba868e0b6b8a9fa
export taiwei_checkout="$(realpath TaiWei-Pin-3D)"
export orfs_checkout="$(realpath ORFS-Research)"
```

逐层求解使用下方的 OpenROAD Research 构建。采用该源码记录的 OpenSTA、GKlib、METIS、ABC gitlinks。已验证的 Linux x86-64 构建环境为 `openroad/ubuntu24.04-dev@sha256:47ca306f8d106c713b7f706283eff3045d9e8e972c7c5654800d101c13b16f75`。

```bash
git submodule update --init --recursive
git apply /absolute/benchmark/openroad-native-edges.patch
git apply /absolute/benchmark/openroad-mirrored-pin-access.patch
bazelisk build -c opt \
  --per_file_copt='external/abc[+]/.*[.]c@-isystem,external/toolchains_llvm++llvm+llvm_toolchain_llvm/include/x86_64-unknown-linux-gnu/c++/v1,-isystem,external/toolchains_llvm++llvm+llvm_toolchain_llvm/include/c++/v1' \
  //:openroad
```

Bazel 构建使用仓库的 Bazel 8.6.0 版本。可执行文件需访问同次构建中的 Tcl 8.6 标准库。分层流程调用 Tcl 的日期格式化功能。应把同版 Tcl 的库目录与 msgcat 1.6 模块正确暴露给解释器。对于以 Bazel 直接启动的文件，可让 `OPENROAD_EXE` 指向 [openroad_launcher.sh](openroad_launcher.sh)，并把二进制与所需模块的绝对位置交给 `AES_OPENROAD_BINARY` 与 `AES_MSGCAT_MODULE`。HotSpot 构建使用 `make SUPERLU=1`，SuperLU 头文件来自构建环境中的 `libsuperlu-dev`。热分析配置使用同一份 HotSpot 源码内的 `examples/3D_swerv_wrapper`。

CTS 与排名复跑锁定 Ubuntu 22.04 发布包。发布包的 SHA-256 为 `1fe0e084dfc67a807f31a67a8f941e8d6dc4c3242cae0bdb0a67e1dae6f1c4a6`。解包后 `usr/bin/openroad` 的 SHA-256 为 `585b40bf769370c0a56770c294f7103c26eff363c5b71e6e2525f39021ea69a3`。它可安装在公开的 `openroad/flow-ubuntu22.04-dev@sha256:c40296c0ca1ce05241c10f09263571524c1cb65f3908ae73d37e38c16f2c9c33` 环境。

把发行包装进上述 Ubuntu 环境后，用 [stage_stock_runtime.sh](stage_stock_runtime.sh) 提取二进制、ELF 加载器、依赖库和 Tcl 标准库。它生成库文件哈希和可直接运行的 `run-openroad`，使 TaiWei 各阶段读到同一套流程参数。验证时的关键系统包为 `libc6 2.35-0ubuntu3.15`、`libgomp1 12.3.0-1ubuntu1~22.04.3`、`libstdc++6 12.3.0-1ubuntu1~22.04.3` 和 `libtcl8.6 8.6.12+dfsg-1build1`。从公开发行包和容器依赖独立提取的版本已重现基线 CTS DEF 的 SHA-256 `13be4e158af5d4477d87bb81224563488aff87c1f3f43e25100889cf8ccdb1d5`。

将发行包保存为构建目录中的 `openroad.deb`，并将下列路径替换为本机的实验脚本和运行目录。

```bash
podman build -f "$benchmark/Containerfile.stock-openroad" -t localhost/aes-stock-openroad "$package_dir"
bash "$benchmark/stage_stock_runtime.sh" localhost/aes-stock-openroad "$run_dir/stock-openroad"
export OPENROAD_CTS_EXE="$run_dir/stock-openroad/run-openroad"
```

同一源码提交的独立 Bazel 构建使用 Tcl 9.0.2，CTS 产生了不同的摆放和跨层网。源码构建可用 `bazelisk build -c opt //:openroad`。对于嵌入式 Tcl 9，[openroad_launcher.sh](openroad_launcher.sh) 会先初始化用于日志的时区。

`OPENROAD_CTS_EXE` 指向 Stock OpenROAD，`OPENROAD_EXE` 指向此次构建的 Research OpenROAD。`YOSYS_EXE`、`VERILATOR_EXE`、`PYTHON_EXE`、`HOTSPOT_EXE` 和 `HOTSPOT_EXAMPLE` 可带绝对路径。实测使用 Python 3.12.16 和 GCC 14。运行需要 Linux、Bash、Git、GNU time、Make、ripgrep（`rg`）及支持 C++20 的编译器。用 `prepare aes128 --config local-config.json` 验证 Verilator 能用当前工具路径编译仿真。如果机器默认的 C++ 编译器版本偏旧，先在 shell 中启用新版编译器，或者在 `aes.environment.PATH` 中将新版工具目录放在前面。用 [run_full_flow.sh](run_full_flow.sh) 在新输出目录启动一次从 RTL 到整栈的运行。
