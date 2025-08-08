#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
改进版法律分类层级查找系统
支持命令行和简单GUI两种模式
"""

import re
import json
from typing import Dict, List, Optional, Tuple
import argparse
import sys


class LegalNode:
    """法律分类节点类"""
    
    def __init__(self, name: str, level: int, parent=None):
        self.name = name.strip()
        self.level = level
        self.parent = parent
        self.children: List['LegalNode'] = []
        
    def add_child(self, child: 'LegalNode'):
        """添加子节点"""
        child.parent = self
        self.children.append(child)
        
    def get_full_path(self) -> str:
        """获取从根节点到当前节点的完整路径"""
        path = []
        node = self
        while node:
            path.append(node.name)
            node = node.parent
        return "/".join(reversed(path))
        
    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            'name': self.name,
            'level': self.level,
            'path': self.get_full_path(),
            'children': [child.to_dict() for child in self.children]
        }
        
    def __str__(self):
        return f"Level {self.level}: {self.name}"


class LegalClassificationTree:
    """法律分类树"""
    
    def __init__(self):
        self.root_nodes: List[LegalNode] = []
        self.all_nodes: List[LegalNode] = []
        
    def build_tree_from_file(self, filename: str):
        """从文件构建分类树"""
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        self._parse_lines(lines)
        
    def _parse_lines(self, lines: List[str]):
        """解析文件行，构建树结构"""
        current_parents = {}  # 记录每个级别的当前父节点
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('|'):
                continue
                
            # 移除行号
            content = re.sub(r'^\d+\|', '', line).strip()
            if not content:
                continue
                
            # 判断层级和内容
            level, name = self._determine_level_and_name(content)
            if not name:
                continue
                
            # 创建节点
            node = LegalNode(name, level)
            self.all_nodes.append(node)
            
            # 确定父节点
            if level == 1:
                # 第一级节点，作为根节点
                self.root_nodes.append(node)
                current_parents = {1: node}
            else:
                # 找到对应的父节点
                parent_level = level - 1
                while parent_level > 0:
                    if parent_level in current_parents:
                        parent = current_parents[parent_level]
                        parent.add_child(node)
                        break
                    parent_level -= 1
                    
                # 更新当前级别的父节点记录
                current_parents[level] = node
                # 清除更深级别的记录
                keys_to_remove = [k for k in current_parents.keys() if k > level]
                for k in keys_to_remove:
                    del current_parents[k]
                    
    def _determine_level_and_name(self, content: str) -> Tuple[int, str]:
        """确定内容的层级和名称"""
        # 移除前导空白以判断层级
        original_content = content
        content = content.lstrip()
        
        if not content:
            return 0, ""
            
        # 第一级：第X部分
        if content.startswith('第') and '部分' in content:
            # 提取"第X部分"后面的实际分类名称
            name = re.sub(r'^第[^部分]*部分', '', content).strip()
            return 1, name if name else content
            
        # 第二级：中文数字、汉字标识
        if re.match(r'^[一二三四五六七八九十]+、', content):
            name = re.sub(r'^[一二三四五六七八九十]+、\s*', '', content)
            return 2, name
            
        # 第三级：数字.
        if re.match(r'^\d+\.', content):
            name = re.sub(r'^\d+\.\s*', '', content)
            return 3, name
            
        # 第四级：(数字)
        if re.match(r'^（\d+）', content):
            name = re.sub(r'^（\d+）\s*', '', content)
            return 4, name
            
        return 0, ""
        
    def search(self, keyword: str, exact_match: bool = False) -> List[dict]:
        """
        根据关键字搜索，返回匹配项的详细信息
        
        Args:
            keyword: 搜索关键字
            exact_match: 是否精确匹配
            
        Returns:
            包含匹配项详细信息的字典列表
        """
        results = []
        
        for node in self.all_nodes:
            if exact_match:
                match = keyword == node.name
            else:
                match = keyword in node.name
                
            if match:
                result = {
                    'name': node.name,
                    'level': node.level,
                    'path': node.get_full_path(),
                    'parent_path': node.parent.get_full_path() if node.parent else "",
                    'children_count': len(node.children)
                }
                results.append(result)
                
        # 按层级排序
        results.sort(key=lambda x: (x['level'], x['name']))
        return results
        
    def search_fuzzy(self, keyword: str, max_results: int = 20) -> List[dict]:
        """
        模糊搜索，支持部分匹配和相似度搜索
        """
        results = []
        keyword_lower = keyword.lower()
        
        for node in self.all_nodes:
            name_lower = node.name.lower()
            
            # 检查各种匹配情况
            score = 0
            if keyword_lower == name_lower:
                score = 100  # 完全匹配
            elif keyword_lower in name_lower:
                score = 80   # 包含匹配
            elif any(char in name_lower for char in keyword_lower):
                score = 60   # 字符匹配
            else:
                continue
                
            result = {
                'name': node.name,
                'level': node.level,
                'path': node.get_full_path(),
                'parent_path': node.parent.get_full_path() if node.parent else "",
                'children_count': len(node.children),
                'score': score
            }
            results.append(result)
            
        # 按得分和层级排序
        results.sort(key=lambda x: (-x['score'], x['level'], x['name']))
        return results[:max_results]
        
    def export_to_json(self, filename: str):
        """将树结构导出为JSON格式"""
        tree_data = {
            'total_nodes': len(self.all_nodes),
            'root_nodes': [node.to_dict() for node in self.root_nodes]
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(tree_data, f, ensure_ascii=False, indent=2)
            
    def get_statistics(self) -> dict:
        """获取树的统计信息"""
        level_counts = {}
        for node in self.all_nodes:
            level = node.level
            level_counts[level] = level_counts.get(level, 0) + 1
            
        return {
            'total_nodes': len(self.all_nodes),
            'root_nodes_count': len(self.root_nodes),
            'max_level': max(node.level for node in self.all_nodes) if self.all_nodes else 0,
            'level_distribution': level_counts
        }
        
    def print_tree(self, node: LegalNode = None, prefix: str = "", is_last: bool = True, max_depth: int = 3):
        """打印树结构（限制深度以避免输出过长）"""
        if node is None:
            for i, root in enumerate(self.root_nodes):
                self.print_tree(root, "", i == len(self.root_nodes) - 1, max_depth)
            return
            
        if node.level > max_depth:
            return
            
        current_prefix = "└── " if is_last else "├── "
        print(f"{prefix}{current_prefix}{node.name}")
        
        next_prefix = prefix + ("    " if is_last else "│   ")
        for i, child in enumerate(node.children):
            self.print_tree(child, next_prefix, i == len(node.children) - 1, max_depth)


def format_search_results(results: List[dict], show_details: bool = True) -> str:
    """格式化搜索结果"""
    if not results:
        return "未找到匹配项"
        
    output = []
    output.append(f"找到 {len(results)} 个匹配项:")
    output.append("=" * 50)
    
    for i, result in enumerate(results, 1):
        output.append(f"{i}. {result['name']}")
        if show_details:
            output.append(f"   完整路径: {result['path']}")
            output.append(f"   层级: {result['level']}")
            if result['children_count'] > 0:
                output.append(f"   子分类数: {result['children_count']}")
            output.append("")
        
    return "\n".join(output)


def command_line_interface():
    """命令行接口"""
    parser = argparse.ArgumentParser(description='法律分类层级查找系统')
    parser.add_argument('--file', '-f', default='rule.txt', help='法律分类文件路径')
    parser.add_argument('--search', '-s', help='搜索关键字')
    parser.add_argument('--exact', '-e', action='store_true', help='精确匹配')
    parser.add_argument('--fuzzy', action='store_true', help='模糊搜索')
    parser.add_argument('--export', help='导出为JSON文件')
    parser.add_argument('--stats', action='store_true', help='显示统计信息')
    parser.add_argument('--tree', action='store_true', help='显示树结构')
    parser.add_argument('--interactive', '-i', action='store_true', help='交互式模式')
    
    args = parser.parse_args()
    
    # 构建分类树
    print("正在加载法律分类数据...")
    tree = LegalClassificationTree()
    try:
        tree.build_tree_from_file(args.file)
    except FileNotFoundError:
        print(f"错误: 找不到文件 {args.file}")
        return
    except Exception as e:
        print(f"错误: 加载文件时出现问题 - {e}")
        return
        
    print(f"已加载 {len(tree.all_nodes)} 个分类节点")
    
    # 根据参数执行相应功能
    if args.stats:
        stats = tree.get_statistics()
        print("\n=== 统计信息 ===")
        print(f"总节点数: {stats['total_nodes']}")
        print(f"根节点数: {stats['root_nodes_count']}")
        print(f"最大层级: {stats['max_level']}")
        print("各层级分布:")
        for level, count in sorted(stats['level_distribution'].items()):
            print(f"  第{level}级: {count}个")
            
    if args.tree:
        print("\n=== 分类树结构 (前3级) ===")
        tree.print_tree(max_depth=3)
        
    if args.export:
        tree.export_to_json(args.export)
        print(f"\n已导出树结构到: {args.export}")
        
    if args.search:
        if args.fuzzy:
            results = tree.search_fuzzy(args.search)
        else:
            results = tree.search(args.search, args.exact)
        print("\n" + format_search_results(results))
        
    if args.interactive or not any([args.search, args.stats, args.tree, args.export]):
        # 交互式模式
        interactive_search(tree)


def interactive_search(tree: LegalClassificationTree):
    """交互式搜索模式"""
    print("\n=== 交互式搜索模式 ===")
    print("输入 'help' 查看帮助, 'quit' 退出")
    
    while True:
        try:
            cmd = input("\n请输入命令或搜索关键字: ").strip()
            
            if not cmd:
                continue
                
            if cmd.lower() in ['quit', 'exit', 'q']:
                print("再见！")
                break
                
            if cmd.lower() == 'help':
                print("""
可用命令:
  <关键字>        - 普通搜索
  exact:<关键字>  - 精确搜索  
  fuzzy:<关键字>  - 模糊搜索
  stats          - 显示统计信息
  tree           - 显示树结构
  export:<文件名> - 导出为JSON
  help           - 显示帮助
  quit           - 退出
                """)
                continue
                
            # 解析命令
            if cmd.startswith('exact:'):
                keyword = cmd[6:].strip()
                results = tree.search(keyword, exact_match=True)
                print(format_search_results(results))
                
            elif cmd.startswith('fuzzy:'):
                keyword = cmd[6:].strip()
                results = tree.search_fuzzy(keyword)
                print(format_search_results(results))
                
            elif cmd == 'stats':
                stats = tree.get_statistics()
                print(f"\n总节点数: {stats['total_nodes']}")
                print(f"根节点数: {stats['root_nodes_count']}")
                print(f"最大层级: {stats['max_level']}")
                
            elif cmd == 'tree':
                print("\n分类树结构 (前3级):")
                tree.print_tree(max_depth=3)
                
            elif cmd.startswith('export:'):
                filename = cmd[7:].strip()
                if filename:
                    tree.export_to_json(filename)
                    print(f"已导出到: {filename}")
                else:
                    print("请指定文件名")
                    
            else:
                # 普通搜索
                results = tree.search(cmd)
                print(format_search_results(results))
                
        except KeyboardInterrupt:
            print("\n\n再见！")
            break
        except Exception as e:
            print(f"发生错误: {e}")


def simple_gui():
    """简单的GUI界面（可选）"""
    try:
        import tkinter as tk
        from tkinter import ttk, scrolledtext, messagebox, filedialog
    except ImportError:
        print("GUI功能需要安装tkinter")
        return
        
    class LegalSearchGUI:
        def __init__(self, master):
            self.master = master
            self.master.title("法律分类查找系统")
            self.master.geometry("800x600")
            
            self.tree = None
            
            # 创建界面
            self.create_widgets()
            
        def create_widgets(self):
            # 文件加载区域
            file_frame = ttk.Frame(self.master)
            file_frame.pack(fill='x', padx=10, pady=5)
            
            ttk.Label(file_frame, text="数据文件:").pack(side='left')
            self.file_var = tk.StringVar(value="rule.txt")
            ttk.Entry(file_frame, textvariable=self.file_var, width=50).pack(side='left', padx=5)
            ttk.Button(file_frame, text="浏览", command=self.browse_file).pack(side='left')
            ttk.Button(file_frame, text="加载", command=self.load_file).pack(side='left', padx=5)
            
            # 搜索区域
            search_frame = ttk.Frame(self.master)
            search_frame.pack(fill='x', padx=10, pady=5)
            
            ttk.Label(search_frame, text="搜索:").pack(side='left')
            self.search_var = tk.StringVar()
            search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=40)
            search_entry.pack(side='left', padx=5)
            search_entry.bind('<Return>', lambda e: self.search())
            
            ttk.Button(search_frame, text="搜索", command=self.search).pack(side='left')
            ttk.Button(search_frame, text="模糊搜索", command=self.fuzzy_search).pack(side='left', padx=5)
            ttk.Button(search_frame, text="清除", command=self.clear_results).pack(side='left')
            
            # 结果显示区域
            result_frame = ttk.Frame(self.master)
            result_frame.pack(fill='both', expand=True, padx=10, pady=5)
            
            ttk.Label(result_frame, text="搜索结果:").pack(anchor='w')
            self.result_text = scrolledtext.ScrolledText(result_frame, wrap='word')
            self.result_text.pack(fill='both', expand=True)
            
            # 状态栏
            self.status_var = tk.StringVar(value="请加载数据文件")
            status_bar = ttk.Label(self.master, textvariable=self.status_var, relief='sunken')
            status_bar.pack(fill='x', side='bottom')
            
        def browse_file(self):
            filename = filedialog.askopenfilename(
                title="选择法律分类文件",
                filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")]
            )
            if filename:
                self.file_var.set(filename)
                
        def load_file(self):
            filename = self.file_var.get()
            if not filename:
                messagebox.showerror("错误", "请选择数据文件")
                return
                
            try:
                self.tree = LegalClassificationTree()
                self.tree.build_tree_from_file(filename)
                self.status_var.set(f"已加载 {len(self.tree.all_nodes)} 个分类节点")
                self.result_text.delete(1.0, tk.END)
                self.result_text.insert(tk.END, "数据加载成功！可以开始搜索。\n")
            except Exception as e:
                messagebox.showerror("错误", f"加载文件失败: {e}")
                
        def search(self):
            if not self.tree:
                messagebox.showwarning("警告", "请先加载数据文件")
                return
                
            keyword = self.search_var.get().strip()
            if not keyword:
                messagebox.showwarning("警告", "请输入搜索关键字")
                return
                
            results = self.tree.search(keyword)
            self.display_results(results, f"搜索 '{keyword}'")
            
        def fuzzy_search(self):
            if not self.tree:
                messagebox.showwarning("警告", "请先加载数据文件")
                return
                
            keyword = self.search_var.get().strip()
            if not keyword:
                messagebox.showwarning("警告", "请输入搜索关键字")
                return
                
            results = self.tree.search_fuzzy(keyword)
            self.display_results(results, f"模糊搜索 '{keyword}'")
            
        def display_results(self, results, title):
            self.result_text.delete(1.0, tk.END)
            
            if not results:
                self.result_text.insert(tk.END, f"{title} - 未找到匹配项\n")
                return
                
            self.result_text.insert(tk.END, f"{title} - 找到 {len(results)} 个匹配项:\n")
            self.result_text.insert(tk.END, "=" * 50 + "\n\n")
            
            for i, result in enumerate(results, 1):
                self.result_text.insert(tk.END, f"{i}. {result['name']}\n")
                self.result_text.insert(tk.END, f"   路径: {result['path']}\n")
                if result['children_count'] > 0:
                    self.result_text.insert(tk.END, f"   子分类: {result['children_count']}个\n")
                self.result_text.insert(tk.END, "\n")
                
        def clear_results(self):
            self.result_text.delete(1.0, tk.END)
            self.search_var.set("")
    
    root = tk.Tk()
    app = LegalSearchGUI(root)
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        # 命令行模式
        command_line_interface()
    else:
        # 尝试启动GUI，失败则进入命令行模式
        try:
            simple_gui()
        except Exception as e:
            print(f"GUI启动失败: {e}")
            print("使用命令行模式...")
            tree = LegalClassificationTree()
            tree.build_tree_from_file('rule.txt')
            interactive_search(tree)
