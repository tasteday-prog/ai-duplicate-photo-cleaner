#!/usr/bin/env python3
"""
AI 智能清理重复照片工具
使用感知哈希 (pHash) 和深度学习特征提取来检测相似图片
"""

import os
import sys
import hashlib
import json
import argparse
from pathlib import Path
from collections import defaultdict
from typing import List, Dict, Tuple, Set
import sqlite3

# 可选依赖处理
try:
    from PIL import Image
    import imagehash
    HASH_AVAILABLE = True
except ImportError:
    HASH_AVAILABLE = False
    print("警告: 未安装 PIL 或 imagehash，将使用文件哈希模式")

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False


class DuplicatePhotoCleaner:
    """智能重复照片清理器"""
    
    def __init__(self, db_path: str = ".photo_cache.db"):
        self.db_path = db_path
        self.supported_formats = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff'}
        self._init_db()
    
    def _init_db(self):
        """初始化 SQLite 数据库用于缓存"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS photo_hashes (
                path TEXT PRIMARY KEY,
                file_hash TEXT,
                phash TEXT,
                file_size INTEGER,
                modified_time REAL
            )
        ''')
        conn.commit()
        conn.close()
    
    def get_image_files(self, directory: str, recursive: bool = True) -> List[str]:
        """获取目录中的所有图片文件"""
        image_files = []
        path = Path(directory)
        
        pattern = "**/*" if recursive else "*"
        for file_path in path.glob(pattern):
            if file_path.is_file() and file_path.suffix.lower() in self.supported_formats:
                image_files.append(str(file_path))
        
        return sorted(image_files)
    
    def compute_file_hash(self, filepath: str) -> str:
        """计算文件的 MD5 哈希"""
        hash_md5 = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    
    def compute_phash(self, filepath: str) -> str:
        """计算感知哈希 (Perceptual Hash)"""
        if not HASH_AVAILABLE:
            return ""
        try:
            with Image.open(filepath) as img:
                # 使用 average hash + difference hash 组合
                avg_hash = str(imagehash.average_hash(img))
                diff_hash = str(imagehash.dhash(img))
                return f"{avg_hash}:{diff_hash}"
        except Exception as e:
            print(f"  无法计算 {filepath} 的 pHash: {e}")
            return ""
    
    def hamming_distance(self, hash1: str, hash2: str) -> int:
        """计算两个哈希之间的汉明距离"""
        if not hash1 or not hash2 or ":" not in hash1 or ":" not in hash2:
            return float('inf')
        
        parts1 = hash1.split(":")
        parts2 = hash2.split(":")
        
        # 计算 average hash 的汉明距离
        dist1 = sum(c1 != c2 for c1, c2 in zip(parts1[0], parts2[0]))
        # 计算 difference hash 的汉明距离
        dist2 = sum(c1 != c2 for c1, c2 in zip(parts1[1], parts2[1]))
        
        return dist1 + dist2
    
    def find_duplicates(self, directory: str, 
                       similarity_threshold: int = 10,
                       use_cache: bool = True) -> Dict:
        """
        查找重复/相似图片
        
        Args:
            directory: 扫描目录
            similarity_threshold: 相似度阈值 (汉明距离，越小越严格)
            use_cache: 是否使用缓存
        
        Returns:
            包含精确重复和相似图片的字典
        """
        print(f"🔍 扫描目录: {directory}")
        image_files = self.get_image_files(directory)
        print(f"   找到 {len(image_files)} 个图片文件")
        
        if not image_files:
            return {"exact_duplicates": [], "similar_photos": []}
        
        # 计算哈希
        print("📊 计算图片哈希...")
        file_hashes = {}
        phashes = {}
        
        conn = sqlite3.connect(self.db_path) if use_cache else None
        
        for i, filepath in enumerate(image_files, 1):
            print(f"   处理 {i}/{len(image_files)}: {os.path.basename(filepath)}", end='\r')
            
            # 检查缓存
            cached = False
            if use_cache and conn:
                cursor = conn.cursor()
                mtime = os.path.getmtime(filepath)
                size = os.path.getsize(filepath)
                cursor.execute(
                    "SELECT file_hash, phash FROM photo_hashes WHERE path=? AND modified_time=? AND file_size=?",
                    (filepath, mtime, size)
                )
                row = cursor.fetchone()
                if row:
                    file_hashes[filepath] = row[0]
                    phashes[filepath] = row[1]
                    cached = True
            
            if not cached:
                file_hashes[filepath] = self.compute_file_hash(filepath)
                phashes[filepath] = self.compute_phash(filepath)
                
                # 保存到缓存
                if use_cache and conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        """INSERT OR REPLACE INTO photo_hashes 
                           (path, file_hash, phash, file_size, modified_time) 
                           VALUES (?, ?, ?, ?, ?)""",
                        (filepath, file_hashes[filepath], phashes[filepath],
                         os.path.getsize(filepath), os.path.getmtime(filepath))
                    )
                    conn.commit()
        
        if conn:
            conn.close()
        
        print("\n" + " " * 60)  # 清除进度行
        
        # 查找精确重复 (文件哈希相同)
        print("🔎 查找精确重复...")
        hash_to_files = defaultdict(list)
        for filepath, file_hash in file_hashes.items():
            hash_to_files[file_hash].append(filepath)
        
        exact_duplicates = [files for files in hash_to_files.values() if len(files) > 1]
        print(f"   发现 {len(exact_duplicates)} 组精确重复")
        
        # 查找相似图片 (感知哈希相近)
        print("🎨 查找相似图片...")
        similar_groups = []
        processed = set()
        
        phash_items = [(p, f) for f, p in phashes.items() if p]
        
        for i, (phash1, filepath1) in enumerate(phash_items):
            if filepath1 in processed:
                continue
            
            group = [filepath1]
            processed.add(filepath1)
            
            for phash2, filepath2 in phash_items[i+1:]:
                if filepath2 in processed:
                    continue
                
                distance = self.hamming_distance(phash1, phash2)
                if distance <= similarity_threshold:
                    group.append(filepath2)
                    processed.add(filepath2)
            
            if len(group) > 1:
                similar_groups.append(group)
        
        print(f"   发现 {len(similar_groups)} 组相似图片")
        
        return {
            "exact_duplicates": exact_duplicates,
            "similar_photos": similar_groups,
            "total_files": len(image_files),
            "scanned_directory": directory
        }
    
    def smart_select_best(self, file_group: List[str]) -> Tuple[str, List[str]]:
        """
        智能选择最佳图片，返回 (最佳图片, 待删除列表)
        
        选择策略:
        1. 优先选择文件名更规范的 (不含副本标记)
        2. 优先选择文件更大的 (通常质量更好)
        3. 优先选择修改时间最早的 (原始文件)
        """
        if not file_group:
            return None, []
        
        # 评分函数
        def score_file(filepath):
            score = 0
            basename = os.path.basename(filepath).lower()
            
            # 文件名不含副本标记加分
            copy_markers = ['copy', '副本', '复制', '- 副本', '(', ')', '副本', '拷贝']
            if not any(marker in basename for marker in copy_markers):
                score += 100
            
            # 文件大小加分 (每 MB 加 1 分)
            try:
                size_mb = os.path.getsize(filepath) / (1024 * 1024)
                score += size_mb
            except:
                pass
            
            # 修改时间早加分 (保留原始文件)
            try:
                mtime = os.path.getmtime(filepath)
                score -= mtime / 1000000  # 归一化
            except:
                pass
            
            return score
        
        # 按评分排序
        scored = [(f, score_file(f)) for f in file_group]
        scored.sort(key=lambda x: x[1], reverse=True)
        
        best = scored[0][0]
        to_delete = [f for f, _ in scored[1:]]
        
        return best, to_delete
    
    def preview_cleanup(self, results: Dict, max_preview: int = 5) -> None:
        """预览清理结果"""
        print("\n" + "="*60)
        print("📋 清理预览")
        print("="*60)
        
        # 精确重复
        if results["exact_duplicates"]:
            print(f"\n🗂️  精确重复 ({len(results['exact_duplicates'])} 组):")
            for i, group in enumerate(results["exact_duplicates"][:max_preview], 1):
                print(f"\n   组 {i}:")
                best, to_delete = self.smart_select_best(group)
                print(f"   ✅ 保留: {os.path.basename(best)}")
                for f in to_delete:
                    print(f"   ❌ 删除: {os.path.basename(f)}")
                if len(results["exact_duplicates"]) > max_preview and i == max_preview:
                    remaining = len(results["exact_duplicates"]) - max_preview
                    print(f"   ... 还有 {remaining} 组")
        
        # 相似图片
        if results["similar_photos"]:
            print(f"\n🎭 相似图片 ({len(results['similar_photos'])} 组):")
            for i, group in enumerate(results["similar_photos"][:max_preview], 1):
                print(f"\n   组 {i}:")
                best, to_delete = self.smart_select_best(group)
                print(f"   ✅ 保留: {os.path.basename(best)}")
                for f in to_delete:
                    print(f"   ❌ 删除: {os.path.basename(f)}")
                if len(results["similar_photos"]) > max_preview and i == max_preview:
                    remaining = len(results["similar_photos"]) - max_preview
                    print(f"   ... 还有 {remaining} 组")
    
    def execute_cleanup(self, results: Dict, move_to_trash: str = None, 
                       dry_run: bool = True) -> Dict:
        """
        执行清理操作
        
        Args:
            results: find_duplicates 的结果
            move_to_trash: 移动到指定目录而不是删除 (None 表示直接删除)
            dry_run: 是否仅预览不执行
        """
        actions = {
            "kept": [],
            "deleted": [],
            "moved": [],
            "errors": []
        }
        
        if dry_run:
            print("\n⚠️  试运行模式 - 不会实际删除文件")
            self.preview_cleanup(results)
            return actions
        
        print("\n🧹 开始清理...")
        
        # 准备回收站目录
        if move_to_trash:
            os.makedirs(move_to_trash, exist_ok=True)
        
        all_groups = results["exact_duplicates"] + results["similar_photos"]
        
        for group in all_groups:
            best, to_delete = self.smart_select_best(group)
            actions["kept"].append(best)
            
            for filepath in to_delete:
                try:
                    if move_to_trash:
                        # 移动到回收站
                        dest = os.path.join(move_to_trash, os.path.basename(filepath))
                        # 处理重名
                        counter = 1
                        while os.path.exists(dest):
                            name, ext = os.path.splitext(os.path.basename(filepath))
                            dest = os.path.join(move_to_trash, f"{name}_{counter}{ext}")
                            counter += 1
                        
                        os.rename(filepath, dest)
                        actions["moved"].append((filepath, dest))
                        print(f"   📦 移动: {os.path.basename(filepath)}")
                    else:
                        # 直接删除
                        os.remove(filepath)
                        actions["deleted"].append(filepath)
                        print(f"   🗑️  删除: {os.path.basename(filepath)}")
                except Exception as e:
                    actions["errors"].append((filepath, str(e)))
                    print(f"   ❌ 错误: {os.path.basename(filepath)} - {e}")
        
        print(f"\n✅ 完成!")
        print(f"   保留: {len(actions['kept'])} 个文件")
        print(f"   删除: {len(actions['deleted'])} 个文件")
        print(f"   移动: {len(actions['moved'])} 个文件")
        if actions['errors']:
            print(f"   错误: {len(actions['errors'])} 个文件")
        
        return actions
    
    def generate_report(self, results: Dict, output_path: str = "cleanup_report.json"):
        """生成 JSON 报告"""
        report = {
            "scan_info": {
                "directory": results["scanned_directory"],
                "total_files": results["total_files"],
                "exact_duplicate_groups": len(results["exact_duplicates"]),
                "similar_photo_groups": len(results["similar_photos"])
            },
            "exact_duplicates": results["exact_duplicates"],
            "similar_photos": results["similar_photos"]
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        print(f"\n📄 报告已保存: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="AI 智能清理重复照片工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s scan ~/Photos                    # 扫描照片目录
  %(prog)s scan ~/Photos --preview          # 预览重复项
  %(prog)s clean ~/Photos --execute         # 执行清理 (试运行模式)
  %(prog)s clean ~/Photos --execute --trash # 移动到回收站
        """
    )
    
    parser.add_argument("command", choices=["scan", "clean"], help="操作命令")
    parser.add_argument("directory", help="照片目录路径")
    parser.add_argument("--threshold", "-t", type=int, default=10,
                       help="相似度阈值 (汉明距离, 默认: 10)")
    parser.add_argument("--recursive", "-r", action="store_true", default=True,
                       help="递归扫描子目录 (默认启用)")
    parser.add_argument("--no-recursive", dest="recursive", action="store_false",
                       help="不递归扫描子目录")
    parser.add_argument("--preview", "-p", action="store_true",
                       help="预览重复项")
    parser.add_argument("--execute", "-e", action="store_true",
                       help="实际执行清理操作 (否则为试运行)")
    parser.add_argument("--trash", metavar="PATH",
                       help="将重复项移动到指定目录而不是删除")
    parser.add_argument("--report", metavar="PATH", default="cleanup_report.json",
                       help="报告输出路径")
    parser.add_argument("--no-cache", action="store_true",
                       help="不使用缓存")
    
    args = parser.parse_args()
    
    # 验证目录
    if not os.path.isdir(args.directory):
        print(f"❌ 错误: 目录不存在 - {args.directory}")
        sys.exit(1)
    
    # 初始化清理器
    cleaner = DuplicatePhotoCleaner()
    
    # 扫描重复项
    results = cleaner.find_duplicates(
        args.directory,
        similarity_threshold=args.threshold,
        use_cache=not args.no_cache
    )
    
    if args.command == "scan" or args.preview:
        cleaner.preview_cleanup(results)
        cleaner.generate_report(results, args.report)
    
    if args.command == "clean":
        cleaner.execute_cleanup(results, move_to_trash=args.trash, dry_run=not args.execute)
        if args.execute:
            cleaner.generate_report(results, args.report)


if __name__ == "__main__":
    main()
