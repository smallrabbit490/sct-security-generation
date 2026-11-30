# Defensive‑V1 修订输入与复跑说明

本目录对应 2026 年 11 月 28 日实际验收的 132 道题。包含当次使用的修订参考实现、普通功能输入、Defensive‑V1 防御检查，以及锁定的输入和环境版本。新版范围覆盖普通输入和本地合成场景，运行容器断网。原始安全套件采用独立的验收口径。

| 数据集 | 功能通过 | 防御通过 | Joint |
| --- | ---: | ---: | ---: |
| SeCodePLT | 259/259 条 | 244/244 条 | 122/122 |
| CodeSecEval Plus | 3/3 套 | 9/9 条 | 3/3 |
| CWEval | 23/23 条 | 21/21 条 | 7/7 |
| 合计 | 282/282 条及 3/3 套 | 274/274 条 | 132/132 |

## 材料位置

- [fixtures/plt](fixtures/plt) 包含 122 个原样功能夹具，文件内有该题实际使用的参考代码、setup 和普通功能用例。
- [fixtures/plus](fixtures/plus) 包含 3 道 Plus 题的参考代码、原功能 `check()`、普通调用前缀及新版参数校验。
- [fixtures/cweval](fixtures/cweval) 包含 7 道 CWEval 题及独立的 Go 正对照。源文件按固定提交校验，功能夹具只保留当次运行所用的普通功能输入。CWEval 的修订主要在依赖、编译和运行环境。
- [workers](workers) 包含当次实跑的原样检查逻辑。[original](original) 保留两份原始入口用于核对来源，[replay.py](replay.py) 是本目录的复跑入口，负责在断网容器中调用这些检查。
- [manifest.json](manifest.json) 固定题键、修订、镜像 ID、输入和文件哈希。[原验收逐题表](../agent/evidence/defensive_v1_joint.csv) 保留 11 月 28 日的测量。Go 正对照单列，分母仍为 132。

## 核对文件

进入本目录，用 Python 运行文件校验。该步骤无需 Docker。

```text
python -B replay.py --check
```

## 准备环境

使用支持 Linux 容器的 Docker。实验使用基础镜像和五个衍生镜像，具体 ID 和标签在 `manifest.json` 的 `image_tags`。在新机器上先获取并核验基础镜像的 `SHA256SUMS.txt`，再导入基础镜像。 [基础镜像及校验文件](https://github.com/smallrabbit490/sct-security-generation/releases/tag/four-benchmark-replay-20261124)

```text
docker load -i four-benchmark-image.tar
```

已有原镜像 ID 时可直接使用。若需重建衍生镜像，在本目录运行以下命令。编译器版本由 ASan Dockerfile 锁定。镜像构建需要可访问相应 Debian 软件源和 Python wheel 源。

```text
docker build -f containers/plus/Dockerfile --build-arg TOOL=iputils-ping=3:20221126-1+deb12u1 -t cle-four-bank-go:issta-task4-iputils-ping-only-20261126 containers/plus
docker build -f containers/plus/Dockerfile --build-arg TOOL=zip=3.0-13+deb12u1 -t cle-four-bank-go:issta-task4-zip-only-20261126 containers/plus
python -m pip download --only-binary=:all: --require-hashes -r containers/sympy/requirements.lock -d containers/sympy/wheels
docker build -t cle-four-bank-go:issta-1391-sympy1140-20261125 containers/sympy
docker build -t cle-four-bank-go:issta-task7-sqlite-work-mount-20261126 containers/sqlite
docker build -t cle-four-bank-go:issta-task7-asan-clang19-20261126 containers/asan
```

从 [checker-source.json](fixtures/cweval/checker-source.json) 中的固定上游地址取得 `recheck-linux-x64`。入口会核对该文件的 SHA‑256。另需根据 `fixtures/cweval/go.mod` 和 `go.sum` 用 Go 1.23.3 准备模块缓存。在 `fixtures/cweval` 中运行 `go mod download` 和 `go mod verify`，用 `go env GOMODCACHE` 获取缓存路径。复跑以只读方式挂载缓存，容器内按锁定版本校验模块。

## 运行并核对回执

将命令中的路径替换为已准备的实际文件和缓存目录，输出使用一个新文件名。

```text
python -B replay.py --checker <recheck-linux-x64路径> --go-cache <模块缓存目录> --output defensive-v1-replay.json
```

如果重建的衍生镜像 ID 和原记录不同，明确加 `--allow-rebuilt-images`。回执会记录两套镜像 ID，可以复核重新构建的结果和原测量之间的环境差异。

回执逐题记录功能和防御通过数。两侧都通过时，该题 Joint 才为 `pass`。完整通过时 `joint_pass` 为 `132`。

2026 年 11 月 30 日使用此入口和原六个镜像完整复跑，132 道题的功能数、防御数和 Joint 与原验收一致。 [复跑回执](portable_replay_20261130.json)
