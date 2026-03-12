# 🤖 AI 智能清理重复照片工具

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

一个智能的重复照片检测和清理工具，使用感知哈希 (Perceptual Hash) 和智能选择算法来识别并清理重复或相似的图片。

## ✨ 特性

- 🔍 **精确重复检测** - 基于文件内容的 MD5 哈希检测完全相同的图片
- 🎨 **相似图片识别** - 使用感知哈希 (pHash) 检测视觉上相似的图片
- 🧠 **智能选择** - 自动选择最佳图片保留，删除低质量副本
- 💾 **智能缓存** - SQLite 缓存加速重复扫描
- 🛡️ **安全模式** - 默认试运行模式，确认后再执行删除
- 📊 **详细报告** - 生成 JSON 格式的清理报告

## 🚀 快速开始

### 安装

```bash
# 克隆仓库
git clone https://github.com/tasteday-prog/ai-duplicate-photo-cleaner.git
cd ai-duplicate-photo-cleaner

# 安装依赖
pip install -r requirements.txt
```

### 使用

```bash
# 扫描照片目录
python duplicate_photo_cleaner.py scan ~/Photos

# 预览重复项
python duplicate_photo_cleaner.py scan ~/Photos --preview

# 执行清理 (试运行模式，不会实际删除)
python duplicate_photo_cleaner.py clean ~/Photos --execute

# 实际清理并移动到回收站
python duplicate_photo_cleaner.py clean ~/Photos --execute --trash ./trash
```

## 📖 命令行参数

```
位置参数:
  {scan,clean}          操作命令
  directory             照片目录路径

可选参数:
  -t, --threshold       相似度阈值 (汉明距离, 默认: 10)
  -r, --recursive       递归扫描子目录 (默认启用)
  --no-recursive        不递归扫描子目录
  -p, --preview         预览重复项
  -e, --execute         实际执行清理操作
  --trash PATH          将重复项移动到指定目录
  --report PATH         报告输出路径
  --no-cache            不使用缓存
```

## 🔧 工作原理

1. **文件哈希** - 计算文件的 MD5 哈希值检测完全相同的文件
2. **感知哈希** - 使用 average hash 和 difference hash 检测视觉相似性
3. **汉明距离** - 比较哈希值的汉明距离判断相似程度
4. **智能选择** - 根据文件大小、命名规范、修改时间选择最佳保留项

## 📋 示例输出

```
🔍 扫描目录: /Users/photos
   找到 1250 个图片文件
📊 计算图片哈希...
🔎 查找精确重复...
   发现 15 组精确重复
🎨 查找相似图片...
   发现 8 组相似图片

📋 清理预览
============================================================

🗂️  精确重复 (15 组):

   组 1:
   ✅ 保留: IMG_2024_001.jpg
   ❌ 删除: IMG_2024_001 - 副本.jpg
   ❌ 删除: IMG_2024_001_copy.jpg

🎭 相似图片 (8 组):

   组 1:
   ✅ 保留: vacation_beach.jpg
   ❌ 删除: vacation_beach_edit.jpg
```

## 🛡️ 安全性

- 默认**试运行模式**，不会实际删除任何文件
- 支持**移动到回收站**而不是直接删除
- 生成详细的**JSON 报告**供审核
- 智能选择算法优先保留原始文件

## 📄 许可证

MIT License - 详见 [LICENSE](LICENSE) 文件

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 🙏 致谢

- [imagehash](https://github.com/JohannesBuchner/imagehash) - 感知哈希库
- [Pillow](https://python-pillow.org/) - Python 图像处理库
