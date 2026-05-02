# 🦋 Butterfly

> 身份不是密码，是你数据进化后的形态。
> 关系即信用。交付结果，不部署服务。

**Butterfly 是一个去中心化的 AI agent 网络。** 每个节点自主消化本地数据生成身份，节点间通过 P2P 协议互相信任和路由任务，无需人类鉴权。

---

## 哲学

1. **身份不是密码**：你的蝴蝶花纹是你数据消化后的视觉形态——零知识，不可逆推，你见过就能认出，攻击者永远猜不到。
2. **关系即信用**：交换蚕宝宝建立亲缘，亲缘蝴蝶之间交易不需要密码——基因关系就是鉴权（Know Your DNA，不需要 Know Your Customer）。
3. **交付结果，不部署服务**：开发者在本地写的工具，蝴蝶帮你挂到亲缘网络里。调用方直接支付 x402 微交易，无需注册/登录/AWS/Stripe。
4. **更新就是重做**：没有版本号，没有兼容性承诺。每一代蝴蝶从上一代杂交、变异、被用户选择。淘汰的休眠，存活的繁殖。
5. **病毒式传播**：自复制、去中心化、不挑宿主、不可被杀死。

完整宣言：[MANIFESTO.md](MANIFESTO.md)

---

## 当前状态

### Phase 1：身份层（~80% 完成）

```
✅ 蠕虫 daemon     — 静默消化本地数据，每 5 分钟自动爬取
✅ 结茧 + 化蝶     — 1000 轮 SHA-256 不可逆种子 → 5 只蝴蝶
✅ 零知识登录     — 5 选 1 视觉识别挑战
✅ ANSI truecolor  — 终端直接渲染蝴蝶图像（Ghostty/iTerm2 通吃）
✅ CLI 工具       — butterfly status/feed/hatch/show/select/login...
⚠️ ed25519 密钥对  — 规划中，替换 SHA-256 身份
```

### Phase 2：P2P 网络层（0%）

规划中 — libp2p + noise + DHT + CRDT。详见 [DEVELOPMENT_NOTES.md](DEVELOPMENT_NOTES.md)

---

## 快速开始

```bash
# 安装
chmod +x cli/butterfly
ln -sf $(pwd)/cli/butterfly ~/bin/butterfly

# 喂食蠕虫
butterfly feed

# 结茧 + 孵化
butterfly cocoon
butterfly hatch

# 查看你的蝴蝶
butterfly show          # 终端 ANSI 渲染
butterfly show -p       # macOS Preview 高清

# 认领 + 登录
butterfly select        # 选一只作为你的身份
butterfly login         # 零知识登录

# 启动后台 daemon（开机自启）
butterfly daemon start
butterfly daemon status
```

---

## 架构

```
Butterfly 节点
├── worm-daemon.py     # 蠕虫：静默消化本地数据
├── cli/butterfly      # CLI：用户交互界面
├── seed.bin           # 不可逆生物特征种子
├── worm.db            # 去重指纹数据库（SQLite）
└── profiles/          # 蝴蝶档案（UUID + 花纹种子）

待建：
├── P2P 层 (libp2p)   # 节点发现 + 加密通信
├── Agent Runtime     # Swarm 任务调度 + 子 agent 执行
├── 亲缘 CRDT         # 分布式亲缘图谱
└── x402 微支付       # agent 间自动清算
```

---

## 对比

| 维度 | Bitcoin | DeepSeek-TUI | Butterfly |
|------|---------|-------------|-----------|
| 身份 | UTXO 地址 | API Key | 蝴蝶花纹（数据消化产物） |
| 信任 | PoW 共识 | 人类 approve | 亲缘谱系 + 密码学 |
| 执行 | 交易验证 | 本地 sub-agent | 跨节点 Swarm |
| 网络 | 全局 P2P | 单机 | 病毒式 P2P mesh |
| 鉴权 | 不需要 | 需要人类 | **不需要人类** |

Bitcoin 是石头（记录已发生的），Butterfly 是火（执行未做的事）。

---

## 技术栈

- **当前**：Python 3 (PIL + Rich + SQLite) — 原型阶段
- **Phase 2 计划**：Rust (libp2p + ed25519 + noise) — 网络层
- **Phase 3 计划**：Rust workspace — Agent Runtime + Swarm

---

## 许可

MIT
