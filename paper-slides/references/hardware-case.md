# 硬件/辐照类会议汇报范例（参考案例，非固定模板）

以下范例提炼自一篇 12 页、8–10 分钟的嵌入式硬件辐照故障分析会议报告，展示如何把 `SKILL.md` 中的八条铁律落到具体页面与口播词上。**其他领域（ML、系统、HCI、理论）只借鉴叙事弧线，不要照搬硬件专用页名。**

## 12 页结构案例

1. **Title**：题名 + 双翼 Logo 底对齐 + 研究范围句 + 核心贡献句（不列试验参数卡）。
2. **Background**：空间/边缘应用场景 → 算力与带宽矛盾 → 本文问题。
3. **Research Gap**：已有工作局限 vs 本文突破，3 个研究问题（容差 / 失效路径 / 可恢复性）。
4. **Hardware & Beam**：器件爆炸图 + 粒子输运（如 NIST PSTAR）曲线；口播讲「集成度越高 → 辐射下故障点越多」，不逐项念规格。
5. **Facility & Telemetry**：束流参数、遥测拓扑、现场照片。
6. **Timeline**：功率曲线 + 级联失效时序表。
7. **Signatures**：母线稳定性、异常平台、物理边界约束条。
8. **Elimination**：自顶向下排除树 + 三维正交法医矩阵。
9. **Mechanism**：供电拓扑 + 4 步死锁循环 + 判据；末尾收束为架构结论（「不是计算崩溃，而是供电/复位架构失效」）。
10. **Hardening**：失败教训 → 3 条并列加固措施（标签同构）。
11. **Summary**：2×2 四条论文贡献（系统级表征 / 新失效模式 / 跨层归因 / 加固要求），试验参数（如 `4 nm`、`6.28 W`、`1–3 年`）只作 13pt 证据说明；future work 仅保留原文依据。
12. **Conclusion / Thank you**：结论卡 + 资助 + Q&A 引导。

## 术语口语化与反向检索案例

- **反向检索典型高危幻觉词**（原论文未出现时命中即删）：具体轮次（`15 runs`）、未验证阈值（`500 ms`、`<54°C`）、未提及任务/飞行计划代号。
- **缩写连字符读音**：`S-E-F-I`、`P-M-I-C`、`M-E-V`；通行读音 `COTS` → `cots`。
- **硬件生僻词换口语**：`phenomenology` → `what we observed`；`forensics` → `ruling out causes`；`sequencer` → `power-control chip`；`decoupling` → `capacitors`；`avionics` → `satellite electronics`；`in-band/out-of-band` → `inside the module` / `independent supervisor`。
- **改稿防丢数字教训**：notes 曾因局部正则替换丢掉 `0.053 W/min`、`742.6/745.0 mA` 等测量值；改备注一律按整页重写并读回核对。
