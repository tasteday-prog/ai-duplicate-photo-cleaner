"""单元测试"""
import unittest
import os
import tempfile
import shutil
from duplicate_photo_cleaner import DuplicatePhotoCleaner


class TestDuplicatePhotoCleaner(unittest.TestCase):
    
    def setUp(self):
        self.cleaner = DuplicatePhotoCleaner(db_path=":memory:")
        self.test_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_get_image_files(self):
        """测试图片文件扫描"""
        # 创建测试文件
        open(os.path.join(self.test_dir, "test.jpg"), 'w').close()
        open(os.path.join(self.test_dir, "test.png"), 'w').close()
        open(os.path.join(self.test_dir, "test.txt"), 'w').close()
        
        files = self.cleaner.get_image_files(self.test_dir, recursive=False)
        self.assertEqual(len(files), 2)
        self.assertTrue(all(f.endswith(('.jpg', '.png')) for f in files))
    
    def test_compute_file_hash(self):
        """测试文件哈希计算"""
        test_file = os.path.join(self.test_dir, "test.txt")
        with open(test_file, 'w') as f:
            f.write("Hello, World!")
        
        hash1 = self.cleaner.compute_file_hash(test_file)
        hash2 = self.cleaner.compute_file_hash(test_file)
        
        self.assertEqual(hash1, hash2)
        self.assertEqual(len(hash1), 32)  # MD5 哈希长度
    
    def test_smart_select_best(self):
        """测试智能选择"""
        # 创建测试文件
        files = [
            os.path.join(self.test_dir, "original.jpg"),
            os.path.join(self.test_dir, "copy - 副本.jpg"),
            os.path.join(self.test_dir, "image_copy.jpg"),
        ]
        for f in files:
            with open(f, 'w') as fp:
                fp.write("x" * (1000 if "original" in f else 500))
        
        best, to_delete = self.cleaner.smart_select_best(files)
        
        self.assertIn("original", best)
        self.assertEqual(len(to_delete), 2)


if __name__ == '__main__':
    unittest.main()
