# VisionGuard 评委可能追问与回答

> 只读整理说明：本文件基于当前工程中已经存在的脚本、配置、报告和页面入口整理，用于比赛现场演示与答辩准备。本次未运行 Product Console、未打开摄像头、未占用 LiDAR/H30/G60/AI Voice 串口，也未修改主程序源码。

> 相机映射提示：当前工程 `configs/helmet_mount_calibration.json` 记录的头盔演示绑定为 `front_main=/dev/video4`、`rear_left=/dev/video0`、`rear_right=/dev/video2`，且 `rear_left.flip_horizontal=True`。如果现场说明或旧文档写成其他顺序，请以演示前 `device_probe` 和 Product Console 启动输出为准，不在答辩现场临时改底层映射。

## Q1. 这个系统是否已经外场部署？
当前版本是面向比赛演示的 DK2500 端侧闭环原型，重点验证多传感器接入、端侧 AI 推理、本地/网页展示和数据闭环入口。不表述为已经完成外场部署。

## Q2. G60 室内没有定位是不是失败？
不是。GNSS 在室内无法获得有效 fix 是正常现象。系统按 NMEA0183 只读解析，只有 GGA FS>0 或 RMC status=A 才认为是真实 fix；室内 no-fix 时不伪造经纬度，也不参与风险计算。若现场室内无法 fix，可以回放外场真实采集日志，但页面必须标注 REPLAY / OUTDOOR LOG / NOT LIVE GNSS，不能说成实时定位。

## Q3. YOLO 模型是不是你们自己训练的？
当前演示使用 YOLO/OpenVINO 端侧推理链路和类别过滤，不表述为已完成专用训练。数据采集、伪标签复核和 YOLO 导出是后续训练数据闭环入口。

## Q4. 有没有 mAP / precision / recall？
当前没有正式离线评估集和人工真值闭环，因此不声称 mAP、precision、recall 已验证。

## Q5. 伪标注是不是人工标注？
不是。伪标注来自模型输出，只能作为候选标签或复核入口，不能当作 ground truth。

## Q6. NPU 真的参与推理了吗？
演示前通过 OpenVINO 环境检查、Product Console device 字段和 benchmark/live debug 报告复核。如果现场 NPU 不可用，可降级 CPU 并如实说明。

## Q7. 三个摄像头的方向如何对应？
以 `configs/helmet_mount_calibration.json` 和 device_probe 为准，演示前通过画面遮挡确认方向，不在现场临时改底层映射。

## Q8. LiDAR 风险是怎么来的？
LiDAR 提供点云、最近距离、扇区和聚类信息，风险融合根据距离、方向扇区和其他模块状态生成等级与原因。

## Q9. H30 姿态是否参与风险融合？
当前 H30 只读显示 pitch、roll、yaw，yaw display only，不作为核心风险融合依据。

## Q10. Product Console 和 Web Dashboard 有什么区别？
Product Console 是本地现场操作台；Web Dashboard 是局域网展示和 API 复核入口。Web 不允许远程 arm 硬件告警输出。

## Q11. 数据闭环现在到什么程度？
当前具备 dataset capture、pseudo label review 和 YOLO export scaffold，但不声称人工标注、专用训练或正式精度评估完成。

## Q12. STM32 / Arduino 报警模块是否已经和 DK2500 闭环？
不能这样表述。Nano/Arduino 告警端作为独立报警端或扩展端展示，不写成 DK2500 已经控制 Nano/Arduino。

## Q13. 你们系统的创新点是什么？
创新点在于把 DK2500 端侧 AI 推理、多传感器状态汇聚、风险表达、本地产品化界面、Web API、数据闭环入口和真实性边界组织成可复核的工程系统。

## Q14. 后续如何从室内 demo 走向真实部署？
后续需要补充外场 GNSS fix、LiDAR 开阔地专项验证、长时间稳定日志、人工标注数据集、正式精度评估、防水抗震结构和供电安全设计。

