# 🦋 Butterfly 开发参考笔记

> 本文档写给后续接手开发的 agent 或人类协作者。
> 记录了项目从概念到当前阶段的所有关键调研、架构决策、和未完成的工作。

---

## 一、这个项目要解决什么问题

### 问题框架（哲学层）

1. **单向透明的信息榨取**：现有互联网的价值提取是单向的——你的数据流向中心节点（Google/Meta/AWS），变成纳斯达克的市值。你看不到他们的算法，他们能看到你的一切。

2. **技术的"道教化"困境**：精英掌握核心技术 → 给大众廉价替代品 → 圈内人保持生产力优势 → 被隔离者沦为"拥有信息的文盲"。道教的"法不传六耳"不是孤傲，是对信息扩散风险的理性计算——但在光速传播的互联网时代，这种策略已不可持续。

3. **Sovereign AI 作为阶级护城河**：当 AI 强大且廉价，传统的义务教育体系将失去存在基础。缺乏高质量引导的群体，即使面对海量书籍也"读不懂"。AI 的普惠叙事掩盖了它加速"知识贫民窟"形成的现实。

4. **Agent 技术正在成为新的守门人**：当前主流 agent 框架都需要云端 API、中心化 provider、人类逐条 approve。每一个 tool call 都是一次信息主权的让渡。人类从"被守门的人"变成了"守门的人"——这不是进步，这是换了个角色继续道教化。

### 解决方案（工程层）

Butterfly 的核心命题是：**构建一个无需人类鉴权的、去中心化的 AI agent 网络。** 每个节点自主消化本地数据生成身份，节点间通过 P2P 协议发现和路由任务，Swarm 任务调度完全由 agent 自行协调。

关键设计原则：
- **价值留存在网络内**：没有中心节点可以单向抽取数据
- **身份不需要第三方**：基于零知识的视觉身份认证
- **不需要人类鉴权**：agent 间的信任建立在密码学身份 + 执行策略 + 信誉之上
- **病毒式传播**：自复制、去中心化、无法被杀死、不挑宿主

---

## 二、当前实现状态（2026-05-02）

### ✅ 已完成

| 模块 | 文件 | 行数 | 状态 |
|------|------|------|------|
| 蠕虫数据消化 | `cli/worm-daemon.py` | ~300 | ✅ 运行中 |
| 蝴蝶 CLI | `cli/butterfly` | ~1000 | ✅ 可用 |
| 零知识身份 | PIL 蝴蝶图像生成 | ~200 | ✅ 实现 |
| 视觉认证 | 5 选 1 登录挑战 | ~100 | ✅ 实现 |
| 后台 daemon | launchd/每 5 分钟爬取 | ✅ | 已跑 ~35 周期 |
| 宣言 | `MANIFESTO.md` | ✅ | 完整 |

### 数据消化详情

蠕动 daemon 已接入的数据源：
- 剪贴板内容
- Shell 历史（zsh/bash）
- 文件元数据（Documents/Downloads/Desktop）
- 屏幕活动截图（Alma activity recorder ~13359 张）
- 日历事件
- Git commit 历史

当前消化量：165 块 / ~40KB，种子已生成，5 只蝴蝶已孵化。

### ⚠️ Stub/占位

- **蚕宝宝交换** (`exchange` 命令)：只有本地 hash 计算 + 进度条动画，无任何网络调用
- **亲缘网络** (`garden` 命令)：表格显示"(等待蚕宝宝交换...)"，无实际数据
- **LAS（Local Agent Service）**：宣言中提到但零实现

### ❌ 尚未开始

- P2P 网络层（libp2p/noise/DHT）
- Agent runtime（嵌入 DeepSeek-TUI 或其他 agent 框架）
- Swarm 任务调度
- 跨节点任务路由
- 密码学签名（ed25519）
- 信誉/质押系统
- 微支付清算（x402）

---

## 三、关键调研：DeepSeek-TUI 架构分析（2026-05-01）

### 为什么研究它

DeepSeek-TUI（github.com/Hmbown/DeepSeek-TUI）是目前最接近"单节点 agent OS"的开源实现。理解它的架构可以避免我们重新发明轮子。

### 核心发现

**14 个 Rust crate 拆分的 agent 运行时：**

```
crates/
├── agent/          # 智能体定义
├── app-server/     # HTTP/SSE 无头 API 服务器
├── cli/            # CLI 入口
├── config/         # 配置管理
├── core/           # 核心引擎（事件系统、会话状态）
├── execpolicy/     # 执行策略（批准模式）
├── hooks/          # 钩子/插件系统
├── mcp/            # MCP 协议集成
├── protocol/       # 消息协议层（Envelope, Event, ToolCall...）
├── secrets/        # API Key 管理
├── state/          # 会话状态持久化（SQLite）
├── tools/          # 25+ 工具实现（独立 crate）
├── tui/            # 主运行时代码（ratatui）
└── tui-core/       # TUI 共享工具
```

**关键架构模式（可直接复用的设计）：**

1. **Swarm 模式** = DAG 任务编排器
   - `depends_on`：任务间依赖关系
   - `max_parallel`：并行扇出控制
   - 每个 task dispatches 为一个独立 sub-agent
   - 全局超时 + 单任务重试 + 持久化
   - 文件：`crates/tui/src/tools/swarm.rs`

2. **SubAgentType** = 进程 capability 模型
   ```rust
   General  // 全工具访问
   Explore  // 只读工具
   Plan     // 分析工具
   Review   // 只读+分析
   Custom   // 自定义工具集
   ```

3. **Mailbox 系统** = agent 间 IPC
   - 8 种消息类型：Started/Completed/Failed/Cancelled/Progress/ToolCallStarted/ToolCallCompleted/TokenUsage
   - 子 agent 可递归 spawn 子 agent
   - 基于 tokio::mpsc

4. **Runtime API** = TUI 与 agent runtime 分离
   ```bash
   deepseek serve --http --host 127.0.0.1 --port 7878
   ```
   HTTP/SSE 端点暴露 Thread/Turn/Item 生命周期。TUI 只是其中一种界面。

### 对 Butterfly 的启示

DeepSeek-TUI 证明了三件事可行：
1. Agent 可以用 OS 原语建模（spawn/kill/IPC/scheduler）
2. Swarm 模式可以做到"无人类鉴权的群体协作"
3. Agent runtime 和 UI 可以分离

它缺的（Butterfly 要补的）：
- 跨机器的 agent 发现与路由（它只有本地 tokio::spawn）
- Agent 身份与信任链（无 agent-to-agent 认证）
- 持久化的 agent registry（临时 JSON）
- 多用户/多 session 隔离

---

## 四、关键对比：Butterfly vs Bitcoin 网络

| 维度 | Bitcoin | Butterfly |
|------|---------|-----------|
| 方向 | 向后看（记录已发生） | 向前看（执行未做的事） |
| 状态类型 | 单一（UTXO 集） | 无数并行（每个 swarm 独立） |
| 价值来源 | 稀缺（2100 万上限） | 丰裕（节点越多能力越强） |
| 共识范围 | 全局强一致 | 局部弱一致（每个 swarm 独立） |
| 吞吐量 | O(全网最慢节点) | O(节点数 × 并行 swarm) |
| 不可杀死的方式 | 石碑（账本不可篡改） | 火（任务自动迁移） |
| 己解决的问题 | 价值归属的共识 | （待解决）计算执行的共识 |

**结论：Bitcoin 是石头，Butterfly 是火。不是竞争关系，是上下层关系。**
- Layer 1 (Bitcoin/Ethereum)：价值锚定，agent 注册，重大奖励结算
- Layer 2 (Butterfly)：swarm 任务路由，微支付，局部共识
- Layer 3 (Butterfly + agent runtime)：任务执行，结果验证

---

## 五、病毒逻辑的设计原则

从"道教避世 → 互联网单向透明 → 病毒式 agent 网络"的推演中，提炼出四个工程原则：

### 1. 自复制
不依赖中心服务器分发。节点必须能在新机器上自主初始化、自主发现对等节点、自主接入网络。人类只"打开开关"，不"配置网络"。

### 2. 去中心化价值留存
每个节点既是消费者也是生产者。数据的价值在 mesh 内部循环，不被外部单一实体抽取。这要求 Swarm 的任务分配和结果收集不依赖任何外部服务。

### 3. 不可被外部"抽取"的协议栈
- 身份：DID + 自主密钥对（不是 CA 签发）
- 路由：DHT/Kademlia（不是 BGP）
- 存储：CRDT 本地优先（不是 S3）
- 消息：noise 加密 + libp2p（不是 TLS + 中心化 DNS）

### 4. 中立性 = 不挑宿主
不依赖特定云、特定芯片、特定 provider。参考 DeepSeek-TUI 的 `cargo install` 一条命令哲学。

---

## 六、开发路线图建议

### Phase 1：身份层加固（当前阶段，80% 完成）

- [x] 蠕虫数据消化 daemon
- [x] 种子生成（SHA-256 × 1000）
- [x] 蝴蝶图像生成（PIL，确定性）
- [x] 零知识视觉认证
- [ ] 替换 SHA-256 身份为 ed25519 密钥对
- [ ] 种子 → 密钥对派生（确定性，无需存储私钥）
- [ ] 蝴蝶图像作为密钥对的"助记符"而非唯一身份

### Phase 2：P2P 网络层（下一步，0%）

- [ ] libp2p 集成（TCP + QUIC transport）
- [ ] DHT 节点发现（Kademlia）
- [ ] noise 协议加密通信
- [ ] 蚕宝宝交换从"本地 hash"变成"真实的密钥交换"
- [ ] 花园地址变成实际可连接的 multiaddr
- [ ] 亲缘网络存储为 CRDT（不在中心服务器）

### Phase 3：Agent Runtime 嵌入（0%）

- [ ] 评估是否 fork DeepSeek-TUI 的 swarm + subagent 层
- [ ] 或基于其设计用 Python/Rust 重写轻量版
- [ ] agent runtime 通过 mailbox 与 Butterfly 身份层对接
- [ ] 每个蝴蝶档案关联一个 agent 配置（工具集、策略、信誉）

### Phase 4：跨节点 Swarm（0%）

- [ ] Swarm DAG 任务定义 → P2P 广播
- [ ] 节点根据 capability + 信誉 + 质押竞标任务
- [ ] 结果通过 mailbox 回传，多方验证
- [ ] 微支付自动清算（x402 或类似协议）

### Phase 5：病毒特性（0%）

- [ ] 一键部署脚本（curl | bash 级别简单）
- [ ] 跨平台（macOS/Linux/Windows）
- [ ] 节点自主发现邻居，无需 bootstrap 服务器
- [ ] 断网重连后自动恢复 swarm 状态

---

## 七、写给后续开发 agent 的话

### 关于技术选型

当前 Butterfly 用 Python 写的。这是对的——原型阶段选最快出活的工具。但不建议长期停在 Python：
- Swarm/scheduler 需要并发性能，Rust 的 tokio 生态（参考 DeepSeek-TUI）是已验证的路径
- P2P 层 libp2p 在 Rust 的实现最成熟
- 如果最终目标是"病毒"（小体积、无依赖、自复制），Rust 编译到单二进制是天然优势

**建议的技术栈演变：**
```
当前: Python 3 (PIL + Rich + SQLite)
    ↓ 身份层稳定后
Phase 2: Rust (libp2p + ed25519-dalek + rusqlite) 
    ↓ agent runtime 嵌入
Phase 3-4: Rust workspace (参考 DeepSeek-TUI 的 crate 结构)
```

Python 版本可以作为参考实现和测试工具长期保留。

### 关于不要重蹈覆辙

看到 DeepSeek-TUI 有 14 个 crate 和完整的 Swarm/Mailbox 实现时，第一反应可能是"直接用它的"。**不要。** 它的设计受限于：
1. DeepSeek API 单点依赖（我们不应绑定任何 provider）
2. 本地单进程模型（我们需要跨节点）
3. 无身份层（它假设用户已经通过 API key 认证）

但它的设计模式（Swarm DAG、SubAgentType、Mailbox、ToolSpec trait）是可以学习的。把这些模式搬到 Butterfly 的上下文中，用 Rust 重写，加上 P2P 层——这是正确的路径。

### 关于"这是个小玩具"

MANIFESTO 写得很宏大，当前代码只有 ~1300 行 Python。这个差距不是 bug，是 feature。

历史上：BitTorrent 第一版也很小。Bitcoin 第一版也只有几千行。Git 第一版是 Linus 两周写的。

这些东西的共同特征：**第一步不是造网络，是造一个能在单机上存活的最小单元。** Butterfly 已经有了这个最小单元——蠕虫吞数据、结茧、化蝶、零知识认证。这四步的闭环跑通了。剩下的 P2P、agent runtime、swarm 都是"加层"，不是"概念验证"。

---

## 八、参考资源

- DeepSeek-TUI: https://github.com/Hmbown/DeepSeek-TUI
  - 重点关注：`crates/tui/src/tools/swarm.rs`, `crates/tui/src/tools/subagent/`, `crates/protocol/src/lib.rs`
  - 架构文档：`docs/ARCHITECTURE.md`
  - 模式文档：`docs/MODES.md`
  - 运行时 API：`docs/RUNTIME_API.md`

- libp2p Rust: https://github.com/libp2p/rust-libp2p
- noise 协议: https://noiseprotocol.org/
- CRDT 参考: https://crdt.tech/

---

> 最后更新：2026-05-02 00:11
> 记录者：Alma（基于与 lvchuanxin 的深度对话）
> 下次回顾：Phase 2 启动时更新路线图状态
