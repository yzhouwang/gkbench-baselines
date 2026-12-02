# 工作站 2B 推理环境

本次正式对局通过 SSH 隧道在 SuperX-Workstation 的 Intel Core i9-14900KF 上运行。三组服务均绑定工作站的回环接口。V3 来自此前 GKBench 局域网测试的同一 LoRA 和指针头，另外加载了 V6a 和 Cont3。Cont3 的检查点目录为指向 `/data/strands-decider-v2/run/cont3-v1` 的别名。三者共用 Qwen3.5-2B-Base 和 strands-decider 提交 `6039cf8`。进程按模型设置八个 PyTorch 吞吐线程及一个 interop 线程，显式关闭 CUDA，各进程使用不同的物理核。V3 分配的是性能核，另外两组分配的是能效核。各模型间的墙钟耗时不能直接用来衡量模型架构效率。[权重与线程记录](workstation.json)

| 检查点 | 工作站端口 | 时钟与服务来源 |
|---|---:|---|
| ckpt-v3-2b | 18263 | SuperX-Workstation CPU |
| ckpt-cont3-v1-2b | 18264 | SuperX-Workstation CPU |
| ckpt-v6a-2b | 18265 | SuperX-Workstation CPU |

通过三条独立隧道检查了模型名称、路径、基座及实际推理设备。启动时工作站的 RTX 5090 有 27,787 / 32,607 MiB 显存已占用，其中两个现有服务进程合计约 27 GiB。本次保持原有服务设置。Mac 仅完成 V3 MLX 的健康检查和通用预热，随后清理了本次启动记录。此前 4080 的四个公开战斗提示是另一轮测试；本轮在满载的工作站 CPU 上复测历史长提示时触发了 120 秒超时，未生成可比的四题延迟记录。V3 最初出现多个 CPU 前向同时争用同一组核心、三个完整对局请求超时的情况。其任务服务单独重启，启用一次一个前向和被动 OpenMP 等待，随后只供完整对局使用。权重、线程数和亲和性保持一致。完整对局的 2B 选择和实际延迟见本次逐局记录。

## English

Task inference used three checkpoint-identified CPU services on the i9-14900KF workstation with disjoint CPU affinities. Full-game request times include contention. The V3 process had eight performance cores, the other two had eight efficiency cores each. macOS was used as an SSH client for workstation results. Local MLX warmups and the November RTX 4080 smoke test are separate from them.
