# VisionGuard Traffic Vehicle Images

本批图片用于 VisionGuard YOLO/OpenVINO/NPU 离线车辆识别演示。

图片来源于公开道路交通/自动驾驶数据集或公开样例页面。本批文件实际选用 COCO val2017 公开对象检测数据集中含 car / bus / truck / motorcycle / bicycle 标注的原始图片，并参考 BDD100K / KITTI / Cityscapes / nuImages / nuScenes 等自动驾驶数据集的道路场景要求进行分类整理。

仅用于报告展示和算法离线推理演示。

不作为 VisionGuard 实时主摄现场采集证据。

实时证据以本地 Product Console 摄像头页和 YOLO 实时页为准。

## Scene Counts

- total: 40
- day_city: 10
- dense_traffic: 10
- night_road: 5
- rainy_traffic: 5
- parking_lot: 5
- highway: 5

## Files

- `sources.csv`: filename, source dataset/site, source page URL, scene type, and notes.
- Image files are named like `001_day_city.jpg`.