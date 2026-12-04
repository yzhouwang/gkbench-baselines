# UINet 2.2

S2 使用随仓库发布的 `uinet22.onnx` 提名根动作。这个三成员集成以 yuzeis 的 GKMSUINet Ver2.1-Kummertranen 为起点，用 FanBudget 对公开决策的训练标签微调，并在导出时合入温度 0.6856765449047089。输入采用 UIObs v2，输出 `logit`、`adv` 和 `value`。S2 在 CPU 上只请求 `logit`。训练方法及留出评测见[训练报告](https://github.com/yzhouwang/gkbench-baselines/blob/7b9c36ea5098dd9eac4526246e7f127c1cb8eeca/experiments/gkbench-uinet22-20261203/REPORT.md)。

S2 nominates root actions using the included ONNX ensemble. Its three members were fine-tuned from yuzeis's GKMSUINet Ver2.1-Kummertranen using FanBudget public-decision labels. Temperature scaling is part of the exported graph. The encoder consumes UIObs v2, and S2 requests action logits on CPU. [Upstream encoder and base model](https://github.com/yuzeis/GKMSUINet/tree/1fc50378753bd35fb239bebb77cb315c019915ff)

| 文件 / File | 字节数 / Bytes | SHA-256 |
| --- | ---: | --- |
| [uinet22.onnx](uinet22.onnx) | 32,566,047 | `935c7bae5593f9af5dea1cf9c54daaecdadae9930015ff3e3d45889d5bc47651` |

在仓库根目录安装公开推理包，然后核验模型和九张特征表。已验证的环境为 Python 3.12。下面的 `GKMS_ROOT` 应指向你有权使用的 GKMSProject rules-67 检出，提交为 `a9ba6865266b7bb525775c5f0d3866536c27b91a`。这九张表直接从该检出读取。模型、特征编码器和表文件的 SHA-256 见[版本清单](manifest.json)。

Install the public inference package from the repository root with Python 3.12 and verify the included model and nine feature tables. Set `GKMS_ROOT` to your authorized rules-67 engine checkout at the commit above. The upstream license for the base model is included alongside the repository license. [Upstream MIT notice](LICENSE.upstream) · [Repository MIT license](../../LICENSE)

```sh
python -m pip install -r runtime/s2_model/requirements.txt
export GKMS_ROOT=/path/to/GKMSProject
python tools/prepare_s2_model.py --gkms-root "$GKMS_ROOT"
```

可用 `--observation path/to/uiobs.v2.json` 检查一个公开局面的逐动作概率。 / Add `--observation path/to/uiobs.v2.json` to run the model on a public screen and print probabilities in legal-action order.
