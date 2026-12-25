# canary-config-diff
[![ci](https://github.com/xuange-hu/canary-config-diff/actions/workflows/ci.yml/badge.svg)](https://github.com/xuange-hu/canary-config-diff/actions/workflows/ci.yml)

**配置漂移检测：忽略注释、顺序、引号、布尔值写法等噪声，只报「真正改变运行时行为」的差异。**

零依赖。文本 diff 会在 200 行配置里报出 50 处噪声；本工具把它们压到 1 处真正危险的变化。

## 安装

```bash
pip install "git+https://github.com/xuange-hu/canary-config-diff.git"
canary-config-diff --help  # 装完直接可用；不想装就用 python -m canary_config_diff
```

## 3 步跑通

```bash
printf 'PORT=80\ngenerated_at=1\nDEBUG=true\n' > /tmp/prod.env
printf 'PORT=8080\ngenerated_at=2\nDEBUG=1\n' > /tmp/staging.env
python -m canary_config_diff /tmp/prod.env /tmp/staging.env
python -m canary_config_diff /tmp/prod.env /tmp/staging.env --format json --fail-on-impact
```

真实输出：

```
canary-config-diff: 3 change(s), 1 behaviour-impacting, 2 noise suppressed
  noise  changed  DEBUG: 'true' -> '1'
  IMPACT changed  PORT: '80' -> '8080'
  noise  changed  generated_at: '1' -> '2'
note: behaviour_impact is heuristic: review each key in context; a 'changed' flag means the raw value differs and the key is not a known noise field
```

## 为什么不一样

- **语义归一化**：`true/1/on/yes` 等价、URL 尾部斜杠等价、已知元数据键（generated_at/build_id）自动降噪。
- **抑制可见**：被压掉的噪声数 `noise_suppressed` 显式输出——「静默即失败」的反面，这里刻意让静默可见。
- **嵌套 JSON**：扁平化 `server.host` 后比较，处理配置结构变化。
- **门禁可控**：`--fail-on-impact` 仅在有行为影响时退出 1，适合"配置上线前 diff 卡点"。

## 验证

```bash
PYTHONPATH=src python -m pytest -q
```

## 扩展方向

- 加 per-key 影响规则表（哪些 key 改动需要审批）
- 支持 YAML/TOML（用标准库 tomllib + 自写 YAML 子集）
- 与 secgraph 打通：配置漂移作为行为变更证据

## 同一支舰队

这九个工具共用一套写法：零依赖、确定性、每条结论都带能自己复核的位置（偏移 / 行号 / 指针）。
它们各管一件事，也可以串起来用——报告都是 JSON，喂给下一步不需要适配层。

- [entropy-lens](https://github.com/xuange-hu/entropy-lens) — 字节级香农熵 + HTML 热力图
- [jwt-forensics](https://github.com/xuange-hu/jwt-forensics) — JWT 结构取证
- [constant-time-audit](https://github.com/xuange-hu/constant-time-audit) — 时序侧信道候选点
- [canary-config-diff](https://github.com/xuange-hu/canary-config-diff) — 配置漂移只报改变行为的差异（就是本仓库）
- [blast-radius](https://github.com/xuange-hu/blast-radius) — 凭据泄露的可达范围
- [attest-chain](https://github.com/xuange-hu/attest-chain) — 声明与产物一致性
- [policy-ce-engine](https://github.com/xuange-hu/policy-ce-engine) — agent 工具调用的序列策略
- [prompt-inject-lint](https://github.com/xuange-hu/prompt-inject-lint) — prompt 注入模式静态检查
- [sbom-poison-diff](https://github.com/xuange-hu/sbom-poison-diff) — SBOM 投毒信号对比

要一次性把仓库里所有配置类问题扫成一份 SARIF（含跨引擎互证），用 [seclint](https://github.com/xuange-hu/seclint)。

## 退出码

`0` 正常比较（无影响性变更或未启用 `--fail-on-impact`），`1` `--fail-on-impact` 且存在影响性变更，`2` 输入文件缺失/不可读或 JSON 解析失败（stderr 单行报错，不抛 traceback）。
