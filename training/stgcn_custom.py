# stgcn_custom.py
# MMAction2 动作识别 ST-GCN 自定义训练配置文件
# 存放于 mmaction2/configs/skeleton/stgcn/stgcn_custom.py 执行

_base_ = ['../_base_/default_runtime.py']

# 1. 模型架构定义
model = dict(
    type='RecognizerGCN',
    backbone=dict(
        type='STGCN',
        in_channels=3,            # x, y, score 3维
        edge_importance_weighting=True,
        graph_cfg=dict(layout='mediapipe', strategy='spatial')), # 如果MMAction原生不支持mediapipe，可以选coco，但需在数据层兼容
    cls_head=dict(
        type='GCNHead',
        num_classes=2,            # 深蹲和硬拉 2分类
        in_channels=256,
        loss_cls=dict(type='CrossEntropyLoss'),
        dropout=0.5))

# 2. 数据处理流水线 (Data Pipeline)
dataset_type = 'PoseDataset'
ann_file_train = 'data/your_custom_data/train_data.pkl'
ann_file_val = 'data/your_custom_data/val_data.pkl'

train_pipeline = [
    dict(type='PreNormalize2D'),
    dict(type='GenSkeatMask', dataset='mediapipe'),
    dict(type='UniformSampleFrames', clip_len=100),       # 统一截取为100帧
    dict(type='PoseDecode'),
    dict(type='FormatGCNInput', num_person=1),            # 我们是单人
    dict(type='PackActionInputs')
]

val_pipeline = [
    dict(type='PreNormalize2D'),
    dict(type='GenSkeatMask', dataset='mediapipe'),
    dict(type='UniformSampleFrames', clip_len=100, num_clips=1),
    dict(type='PoseDecode'),
    dict(type='FormatGCNInput', num_person=1),
    dict(type='PackActionInputs')
]

train_dataloader = dict(
    batch_size=16,
    num_workers=2,
    persistent_workers=True,
    sampler=dict(type='DefaultSampler', shuffle=True),
    dataset=dict(
        type=dataset_type,
        ann_file=ann_file_train,
        pipeline=train_pipeline))

val_dataloader = dict(
    batch_size=16,
    num_workers=2,
    persistent_workers=True,
    sampler=dict(type='DefaultSampler', shuffle=False),
    dataset=dict(
        type=dataset_type,
        ann_file=ann_file_val,
        pipeline=val_pipeline))
        
val_evaluator = [dict(type='AccMetric')]
test_evaluator = val_evaluator

# 3. 优化器 (Optimizer) 和 训练循环
optim_wrapper = dict(
    optimizer=dict(
        type='SGD', lr=0.1, momentum=0.9, weight_decay=0.0001))

train_cfg = dict(
    type='EpochBasedTrainLoop', max_epochs=80, val_begin=1, val_interval=5)

param_scheduler = [
    dict(
        type='CosineAnnealingLR',
        eta_min=0,
        T_max=80,
        by_epoch=True,
        convert_to_iter_based=True)
]
