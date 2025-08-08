#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于JSON文件的法律分类层级查找系统
更快速、更高效的版本
"""

import json
import argparse
import sys
from typing import List, Dict, Any


class LegalSearchJSON:
    """基于JSON的法律分类查找系统"""
    
    def __init__(self, json_file: str = "legal_data.json"):
        """初始化，加载JSON数据"""
        self.json_file = json_file
        self.data = None
        self.flat_nodes = []  # 扁平化的节点列表，便于搜索
        
    def load_data(self):
        """加载JSON数据"""
        try:
            with open(self.json_file, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            
            # 创建扁平化的节点列表
            self.flat_nodes = []
            self._flatten_nodes(self.data['root_nodes'])
            
            return True
        except FileNotFoundError:
            print(f"错误: 找不到文件 {self.json_file}")
            return False
        except json.JSONDecodeError as e:
            print(f"错误: JSON文件格式错误 - {e}")
            return False
        except Exception as e:
            print(f"错误: 加载文件时出现问题 - {e}")
            return False
    
    def _flatten_nodes(self, nodes: List[Dict], parent_info: Dict = None):
        """递归扁平化节点树"""
        for node in nodes:
            # 添加节点信息
            flat_node = {
                'name': node['name'],
                'level': node['level'],
                'path': node['path'],
                'children_count': len(node['children'])
            }
            
            # 添加父节点信息
            if parent_info:
                flat_node['parent_name'] = parent_info['name']
                flat_node['parent_path'] = parent_info['path']
            else:
                flat_node['parent_name'] = ""
                flat_node['parent_path'] = ""
            
            self.flat_nodes.append(flat_node)
            
            # 递归处理子节点
            if node['children']:
                self._flatten_nodes(node['children'], node)
    
    def search(self, keyword: str, exact_match: bool = False) -> List[Dict]:
        """
        搜索匹配的节点
        
        Args:
            keyword: 搜索关键字
            exact_match: 是否精确匹配
            
        Returns:
            匹配的节点列表
        """
        if not self.flat_nodes:
            return []
        
        results = []
        keyword_lower = keyword.lower()
        
        for node in self.flat_nodes:
            name_lower = node['name'].lower()
            
            if exact_match:
                match = keyword == node['name']
            else:
                match = keyword_lower in name_lower
            
            if match:
                results.append(node.copy())
        
        # 按层级和名称排序
        results.sort(key=lambda x: (x['level'], x['name']))
        return results
    
    def search_fuzzy(self, keyword: str, max_results: int = 20) -> List[Dict]:
        """
        模糊搜索
        
        Args:
            keyword: 搜索关键字
            max_results: 最大结果数量
            
        Returns:
            按相似度排序的匹配结果
        """
        if not self.flat_nodes:
            return []
        
        results = []
        keyword_lower = keyword.lower()
        
        for node in self.flat_nodes:
            name_lower = node['name'].lower()
            
            # 计算匹配分数
            score = 0
            if keyword_lower == name_lower:
                score = 100  # 完全匹配
            elif keyword_lower in name_lower:
                score = 80   # 包含匹配
            elif any(char in name_lower for char in keyword_lower):
                score = 60   # 字符匹配
            else:
                continue
            
            result = node.copy()
            result['score'] = score
            results.append(result)
        
        # 按得分和层级排序
        results.sort(key=lambda x: (-x['score'], x['level'], x['name']))
        return results[:max_results]
    
    def get_node_by_path(self, path: str) -> Dict:
        """根据路径获取节点信息"""
        for node in self.flat_nodes:
            if node['path'] == path:
                return node
        return None
    
    def get_children(self, parent_path: str) -> List[Dict]:
        """获取指定节点的所有子节点"""
        children = []
        for node in self.flat_nodes:
            if node.get('parent_path') == parent_path:
                children.append(node)
        return children
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        if not self.data:
            return {}
        
        level_counts = {}
        for node in self.flat_nodes:
            level = node['level']
            level_counts[level] = level_counts.get(level, 0) + 1
        
        return {
            'total_nodes': len(self.flat_nodes),
            'root_nodes_count': len(self.data['root_nodes']),
            'max_level': max(node['level'] for node in self.flat_nodes) if self.flat_nodes else 0,
            'level_distribution': level_counts
        }
    
    def print_tree(self, max_level: int = 3):
        """打印树结构"""
        if not self.data:
            return
        
        def print_node(node: Dict, prefix: str = "", is_last: bool = True, current_level: int = 1):
            if current_level > max_level:
                return
            
            current_prefix = "└── " if is_last else "├── "
            print(f"{prefix}{current_prefix}{node['name']}")
            
            if node['children'] and current_level < max_level:
                next_prefix = prefix + ("    " if is_last else "│   ")
                for i, child in enumerate(node['children']):
                    print_node(child, next_prefix, i == len(node['children']) - 1, current_level + 1)
        
        for i, root in enumerate(self.data['root_nodes']):
            print_node(root, "", i == len(self.data['root_nodes']) - 1)


def format_search_results(results: List[Dict], show_details: bool = True) -> str:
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
            if 'score' in result:
                output.append(f"   匹配度: {result['score']}")
            output.append("")
    
    return "\n".join(output)


def command_line_interface():
    """命令行接口"""
    parser = argparse.ArgumentParser(description='基于JSON的法律分类层级查找系统')
    parser.add_argument('--json', '-j', default='legal_data.json', help='JSON数据文件路径')
    parser.add_argument('--search', '-s', help='搜索关键字')
    parser.add_argument('--exact', '-e', action='store_true', help='精确匹配')
    parser.add_argument('--fuzzy', action='store_true', help='模糊搜索')
    parser.add_argument('--stats', action='store_true', help='显示统计信息')
    parser.add_argument('--tree', action='store_true', help='显示树结构')
    parser.add_argument('--interactive', '-i', action='store_true', help='交互式模式')
    parser.add_argument('--path', '-p', help='根据路径查找节点')
    
    args = parser.parse_args()
    
    # 初始化搜索系统
    print("正在加载法律分类数据...")
    search_system = LegalSearchJSON(args.json)
    
    if not search_system.load_data():
        return
    
    stats = search_system.get_statistics()
    print(f"已加载 {stats['total_nodes']} 个分类节点")
    
    # 执行相应功能
    if args.stats:
        print("\n=== 统计信息 ===")
        print(f"总节点数: {stats['total_nodes']}")
        print(f"根节点数: {stats['root_nodes_count']}")
        print(f"最大层级: {stats['max_level']}")
        print("各层级分布:")
        for level, count in sorted(stats['level_distribution'].items()):
            print(f"  第{level}级: {count}个")
    
    if args.tree:
        print("\n=== 分类树结构 (前3级) ===")
        search_system.print_tree(max_level=3)
    
    if args.path:
        node = search_system.get_node_by_path(args.path)
        if node:
            print(f"\n节点信息:")
            print(f"名称: {node['name']}")
            print(f"完整路径: {node['path']}")
            print(f"层级: {node['level']}")
            print(f"子分类数: {node['children_count']}")
        else:
            print(f"\n未找到路径为 '{args.path}' 的节点")
    
    if args.search:
        if args.fuzzy:
            results = search_system.search_fuzzy(args.search)
        else:
            results = search_system.search(args.search, args.exact)
        print("\n" + format_search_results(results))
    
    if args.interactive or not any([args.search, args.stats, args.tree, args.path]):
        interactive_search(search_system)


def interactive_search(search_system: LegalSearchJSON):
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
  path:<路径>     - 根据路径查找节点
  children:<路径> - 查看指定节点的子节点
  stats          - 显示统计信息
  tree           - 显示树结构
  help           - 显示帮助
  quit           - 退出
                """)
                continue
            
            # 解析命令
            if cmd.startswith('exact:'):
                keyword = cmd[6:].strip()
                results = search_system.search(keyword, exact_match=True)
                print(format_search_results(results))
            
            elif cmd.startswith('fuzzy:'):
                keyword = cmd[6:].strip()
                results = search_system.search_fuzzy(keyword)
                print(format_search_results(results))
            
            elif cmd.startswith('path:'):
                path = cmd[5:].strip()
                node = search_system.get_node_by_path(path)
                if node:
                    print(f"\n节点信息:")
                    print(f"名称: {node['name']}")
                    print(f"完整路径: {node['path']}")
                    print(f"层级: {node['level']}")
                    print(f"子分类数: {node['children_count']}")
                else:
                    print(f"未找到路径为 '{path}' 的节点")
            
            elif cmd.startswith('children:'):
                path = cmd[9:].strip()
                children = search_system.get_children(path)
                if children:
                    print(f"\n'{path}' 的子节点:")
                    for i, child in enumerate(children, 1):
                        print(f"{i}. {child['name']} (层级: {child['level']})")
                else:
                    print(f"'{path}' 没有子节点或路径不存在")
            
            elif cmd == 'stats':
                stats = search_system.get_statistics()
                print(f"\n总节点数: {stats['total_nodes']}")
                print(f"根节点数: {stats['root_nodes_count']}")
                print(f"最大层级: {stats['max_level']}")
            
            elif cmd == 'tree':
                print("\n分类树结构 (前3级):")
                search_system.print_tree(max_level=3)
            
            else:
                # 普通搜索
                results = search_system.search(cmd)
                print(format_search_results(results))
        
        except KeyboardInterrupt:
            print("\n\n再见！")
            break
        except Exception as e:
            print(f"发生错误: {e}")


def benchmark_comparison():
    """性能对比测试"""
    import time
    
    print("=== 性能对比测试 ===")
    
    # 测试JSON版本
    start_time = time.time()
    json_system = LegalSearchJSON()
    json_system.load_data()
    json_load_time = time.time() - start_time
    
    start_time = time.time()
    json_results = json_system.search("合同")
    json_search_time = time.time() - start_time
    
    print(f"JSON版本:")
    print(f"  加载时间: {json_load_time:.4f}秒")
    print(f"  搜索时间: {json_search_time:.4f}秒")
    print(f"  搜索结果: {len(json_results)}个")
    
    # 如果存在原版本，也测试一下
    try:
        from legal_search_enhanced import LegalClassificationTree
        
        start_time = time.time()
        tree = LegalClassificationTree()
        tree.build_tree_from_file('rule.txt')
        tree_load_time = time.time() - start_time
        
        start_time = time.time()
        tree_results = tree.search("合同")
        tree_search_time = time.time() - start_time
        
        print(f"\n原版本:")
        print(f"  加载时间: {tree_load_time:.4f}秒")
        print(f"  搜索时间: {tree_search_time:.4f}秒")
        print(f"  搜索结果: {len(tree_results)}个")
        
        print(f"\n性能提升:")
        print(f"  加载速度提升: {tree_load_time/json_load_time:.1f}倍")
        print(f"  搜索速度提升: {tree_search_time/json_search_time:.1f}倍")
        
    except ImportError:
        print("\n原版本不可用，无法进行对比")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == '--benchmark':
        benchmark_comparison()
    elif len(sys.argv) > 1:
        command_line_interface()
    else:
        # 默认交互模式
        search_system = LegalSearchJSON()
        if search_system.load_data():
            stats = search_system.get_statistics()
            print(f"已加载 {stats['total_nodes']} 个分类节点")
            interactive_search(search_system)
        else:
            print("数据加载失败！")
