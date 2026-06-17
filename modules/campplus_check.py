"""
CAM++ 模型检查辅助模块
检查 CAM++ 模型是否已下载到本地
"""

import os


def check_campplus(campplus_dir: str = "models/campplus",
                   log_func=None) -> bool:
    """
    检查 CAM++ 模型是否可用
    不自动下载，仅检查本地是否存在
    :param campplus_dir: CAM++ 缓存目录
    :param log_func: 日志输出函数
    :return: 是否就绪
    """
    # 检查 ModelScope 默认缓存路径
    possible_paths = [
        # 用户指定的目录
        os.path.join(campplus_dir, "iic/speech_campplus_sv_zh-cn_16k-common"),
        # ModelScope 默认缓存
        os.path.expanduser("~/.cache/modelscope/hub/iic/speech_campplus_sv_zh-cn_16k-common"),
        # 直接指定的目录（可能已包含模型文件）
        campplus_dir,
    ]

    # Windows 上也可能是 D 盘
    if os.name == 'nt':
        possible_paths.append(
            os.path.expanduser("~/.cache/modelscope/hub/iic/speech_campplus_sv_zh-cn_16k-common")
        )

    for path in possible_paths:
        if os.path.isdir(path):
            # 检查目录中是否有模型相关文件
            files = os.listdir(path)
            # CAM++ 模型目录通常包含 configuration.json 或 .pt/.pth 文件
            model_files = [f for f in files if f.endswith(('.json', '.pt', '.pth', '.bin', '.yaml', '.py'))]
            if model_files:
                if log_func:
                    log_func(f"CAM++ 模型已找到: {path}", "success")
                return True

    if log_func:
        log_func("CAM++ 模型未找到，首次运行时会自动从 ModelScope 下载", "info")
        log_func("如果自动下载失败，请运行以下命令手动下载:", "info")
        log_func('python -c "from modelscope.hub.snapshot_download import snapshot_download; snapshot_download(\'iic/speech_campplus_sv_zh-cn_16k-common\', cache_dir=\'models/campplus\')"', "info")
    return False