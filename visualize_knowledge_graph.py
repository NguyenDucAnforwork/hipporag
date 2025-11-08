"""
Knowledge Graph Visualization Tool for HippoRAG
Xuất phát từ hàm index() trong HippoRAG.py
Visualize entities, passages, và relationships trong knowledge graph
"""

import os
import json
import pickle
from typing import Dict, List, Tuple, Optional, Set
import logging
from pathlib import Path

# Visualization libraries
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
import networkx as nx
import igraph as ig
from collections import defaultdict

# Interactive visualization
try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False
    print("Warning: plotly not installed. Install with: pip install plotly")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HippoRAGVisualizer:
    """
    Visualize HippoRAG Knowledge Graph
    
    Hỗ trợ:
    - Trực quan hóa toàn bộ knowledge graph
    - Highlight specific entities/passages
    - Export ra nhiều formats (HTML, PNG, JSON)
    - Interactive exploration
    """
    
    def __init__(self, hipporag_instance=None, working_dir: Optional[str] = None):
        """
        Parameters:
        -----------
        hipporag_instance: HippoRAG object
            Instance của HippoRAG đã được index
        working_dir: str
            Thư mục chứa graph.pickle và embedding stores
        """
        self.hippo = hipporag_instance
        self.working_dir = working_dir
        
        # Load graph và stores
        if hipporag_instance:
            self.graph = hipporag_instance.graph
            self.entity_store = hipporag_instance.entity_embedding_store
            self.chunk_store = hipporag_instance.chunk_embedding_store
            self.fact_store = hipporag_instance.fact_embedding_store
            self.working_dir = hipporag_instance.working_dir
        elif working_dir:
            self._load_from_directory(working_dir)
        else:
            raise ValueError("Phải provide hipporag_instance hoặc working_dir")
            
        # Statistics
        self.stats = self._compute_statistics()
        
    def _load_from_directory(self, working_dir: str):
        """Load graph và stores từ working directory"""
        graph_path = os.path.join(working_dir, "graph.pickle")
        
        if not os.path.exists(graph_path):
            raise FileNotFoundError(f"Graph file not found at {graph_path}")
            
        logger.info(f"Loading graph from {graph_path}")
        self.graph = ig.Graph.Read_Pickle(graph_path)
        
        # Load stores nếu cần
        # TODO: Implement loading embedding stores if needed
        
    def _compute_statistics(self) -> Dict:
        """Tính toán statistics của graph"""
        stats = {
            'num_nodes': self.graph.vcount(),
            'num_edges': self.graph.ecount(),
            'is_directed': self.graph.is_directed(),
        }
        
        if self.hippo:
            stats.update({
                'num_entities': len(self.entity_store.get_all_ids()),
                'num_passages': len(self.chunk_store.get_all_ids()),
                'num_facts': len(self.fact_store.get_all_ids()),
            })
            
        return stats
        
    def print_statistics(self):
        """In ra statistics của knowledge graph"""
        print("\n" + "="*60)
        print("HIPPORAG KNOWLEDGE GRAPH STATISTICS")
        print("="*60)
        
        for key, value in self.stats.items():
            key_display = key.replace('_', ' ').title()
            print(f"{key_display:.<40} {value}")
            
        print("="*60 + "\n")
        
    def visualize_subgraph(self, 
                          center_nodes: List[str], 
                          max_depth: int = 2,
                          output_file: Optional[str] = None,
                          interactive: bool = True,
                          layout: str = 'kamada_kawai'):
        """
        Visualize subgraph xung quanh các center nodes
        
        Parameters:
        -----------
        center_nodes: List[str]
            Danh sách node IDs làm center
        max_depth: int
            Độ sâu tìm kiếm từ center nodes
        output_file: str
            Nếu provided, save visualization
        interactive: bool
            Nếu True, tạo interactive HTML visualization
        layout: str
            Layout algorithm: 'kamada_kawai', 'fr', 'circle', 'tree'
        """
        # Get subgraph
        node_indices = self._get_neighborhood(center_nodes, max_depth)
        subgraph = self.graph.subgraph(node_indices)
        
        logger.info(f"Subgraph: {len(node_indices)} nodes, {subgraph.ecount()} edges")
        
        if interactive and PLOTLY_AVAILABLE:
            self._visualize_interactive_plotly(subgraph, center_nodes, output_file, layout)
        else:
            self._visualize_matplotlib(subgraph, center_nodes, output_file, layout)
            
    def _get_neighborhood(self, center_nodes: List[str], max_depth: int) -> List[int]:
        """Lấy neighborhood của center nodes với max_depth"""
        # Convert node names to indices
        name_to_idx = {v['name']: v.index for v in self.graph.vs}
        center_indices = [name_to_idx[node] for node in center_nodes if node in name_to_idx]
        
        if not center_indices:
            logger.warning("No valid center nodes found")
            return []
            
        # BFS to get neighborhood
        visited = set(center_indices)
        queue = [(idx, 0) for idx in center_indices]
        
        while queue:
            node_idx, depth = queue.pop(0)
            
            if depth < max_depth:
                # Get neighbors
                neighbors = self.graph.neighbors(node_idx, mode='all')
                
                for neighbor_idx in neighbors:
                    if neighbor_idx not in visited:
                        visited.add(neighbor_idx)
                        queue.append((neighbor_idx, depth + 1))
                        
        return list(visited)
        
    def _visualize_matplotlib(self, 
                             graph: ig.Graph, 
                             center_nodes: List[str],
                             output_file: Optional[str],
                             layout: str):
        """Visualize sử dụng matplotlib"""
        # Convert to NetworkX for better visualization
        nx_graph = self._igraph_to_networkx(graph)
        
        # Setup figure
        fig, ax = plt.subplots(figsize=(20, 16))
        
        # Choose layout
        if layout == 'kamada_kawai':
            pos = nx.kamada_kawai_layout(nx_graph)
        elif layout == 'spring' or layout == 'fr':
            pos = nx.spring_layout(nx_graph, k=2, iterations=50)
        elif layout == 'circle':
            pos = nx.circular_layout(nx_graph)
        else:
            pos = nx.spring_layout(nx_graph)
            
        # Determine node types và colors
        node_colors = []
        node_sizes = []
        
        for node in nx_graph.nodes():
            # Determine if entity or passage based on naming convention
            # Entity nodes usually have 'entity-' prefix from embedding_store
            if node.startswith('entity-'):
                color = '#FF6B6B'  # Red for entities
                size = 800
            elif node.startswith('chunk-'):
                color = '#4ECDC4'  # Teal for passages
                size = 1200
            else:
                color = '#95E1D3'  # Light green for other
                size = 600
                
            # Highlight center nodes
            if node in center_nodes:
                color = '#FFD700'  # Gold for center
                size = 1500
                
            node_colors.append(color)
            node_sizes.append(size)
            
        # Draw network
        nx.draw_networkx_nodes(nx_graph, pos, 
                              node_color=node_colors,
                              node_size=node_sizes,
                              alpha=0.8,
                              ax=ax)
        
        nx.draw_networkx_edges(nx_graph, pos,
                              edge_color='gray',
                              alpha=0.3,
                              arrows=True,
                              arrowsize=10,
                              ax=ax)
        
        # Draw labels for important nodes
        labels = {}
        for node in nx_graph.nodes():
            if node in center_nodes or nx_graph.degree(node) > 5:
                # Truncate long labels
                label = node.split('-')[-1][:20]
                labels[node] = label
                
        nx.draw_networkx_labels(nx_graph, pos, labels,
                               font_size=8,
                               font_weight='bold',
                               ax=ax)
        
        # Legend
        entity_patch = mpatches.Patch(color='#FF6B6B', label='Entities')
        passage_patch = mpatches.Patch(color='#4ECDC4', label='Passages')
        center_patch = mpatches.Patch(color='#FFD700', label='Center Nodes')
        ax.legend(handles=[entity_patch, passage_patch, center_patch], 
                 loc='upper right', fontsize=12)
        
        ax.set_title(f'HippoRAG Knowledge Graph Visualization\n'
                    f'{graph.vcount()} nodes, {graph.ecount()} edges',
                    fontsize=16, fontweight='bold')
        ax.axis('off')
        
        plt.tight_layout()
        
        if output_file:
            plt.savefig(output_file, dpi=300, bbox_inches='tight')
            logger.info(f"Saved visualization to {output_file}")
        else:
            plt.show()
            
    def _visualize_interactive_plotly(self,
                                     graph: ig.Graph,
                                     center_nodes: List[str],
                                     output_file: Optional[str],
                                     layout: str):
        """Tạo interactive visualization với Plotly"""
        # Get layout
        if layout == 'kamada_kawai':
            layout_algo = graph.layout_kamada_kawai()
        elif layout == 'fr':
            layout_algo = graph.layout_fruchterman_reingold()
        elif layout == 'circle':
            layout_algo = graph.layout_circle()
        else:
            layout_algo = graph.layout_auto()
            
        # Extract coordinates
        coords = {v['name']: (layout_algo[i][0], layout_algo[i][1]) 
                 for i, v in enumerate(graph.vs)}
        
        # Create edges trace
        edge_x = []
        edge_y = []
        
        for edge in graph.es:
            source = graph.vs[edge.source]['name']
            target = graph.vs[edge.target]['name']
            
            x0, y0 = coords[source]
            x1, y1 = coords[target]
            
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])
            
        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            line=dict(width=0.5, color='#888'),
            hoverinfo='none',
            mode='lines',
            name='Edges'
        )
        
        # Create nodes trace
        node_x = []
        node_y = []
        node_text = []
        node_color = []
        node_size = []
        
        for v in graph.vs:
            name = v['name']
            x, y = coords[name]
            
            node_x.append(x)
            node_y.append(y)
            
            # Node info
            degree = graph.degree(v.index)
            node_text.append(f"Node: {name[:50]}<br>Degree: {degree}")
            
            # Color based on type
            if name.startswith('entity-'):
                color = '#FF6B6B'
                size = 10
            elif name.startswith('chunk-'):
                color = '#4ECDC4'
                size = 15
            else:
                color = '#95E1D3'
                size = 8
                
            if name in center_nodes:
                color = '#FFD700'
                size = 20
                
            node_color.append(color)
            node_size.append(size)
            
        node_trace = go.Scatter(
            x=node_x, y=node_y,
            mode='markers',
            hoverinfo='text',
            text=node_text,
            marker=dict(
                size=node_size,
                color=node_color,
                line=dict(width=1, color='white')
            ),
            name='Nodes'
        )
        
        # Create figure
        fig = go.Figure(data=[edge_trace, node_trace],
                       layout=go.Layout(
                           title=f'HippoRAG Knowledge Graph<br>{graph.vcount()} nodes, {graph.ecount()} edges',
                           titlefont_size=16,
                           showlegend=True,
                           hovermode='closest',
                           margin=dict(b=20, l=5, r=5, t=40),
                           annotations=[dict(
                               text="Interactive HippoRAG Visualization",
                               showarrow=False,
                               xref="paper", yref="paper",
                               x=0.005, y=-0.002
                           )],
                           xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                           yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                           plot_bgcolor='white',
                           height=800
                       ))
        
        if output_file:
            if not output_file.endswith('.html'):
                output_file += '.html'
            fig.write_html(output_file)
            logger.info(f"Saved interactive visualization to {output_file}")
        else:
            fig.show()
            
    def _igraph_to_networkx(self, graph: ig.Graph) -> nx.Graph:
        """Convert igraph to NetworkX"""
        if graph.is_directed():
            nx_graph = nx.DiGraph()
        else:
            nx_graph = nx.Graph()
            
        # Add nodes
        for v in graph.vs:
            nx_graph.add_node(v['name'])
            
        # Add edges
        for edge in graph.es:
            source = graph.vs[edge.source]['name']
            target = graph.vs[edge.target]['name']
            nx_graph.add_edge(source, target)
            
        return nx_graph
        
    def export_graph_json(self, output_file: str):
        """Export graph structure ra JSON format"""
        graph_data = {
            'nodes': [],
            'edges': [],
            'statistics': self.stats
        }
        
        # Export nodes
        for v in self.graph.vs:
            node_data = {
                'id': v['name'],
                'index': v.index,
                'degree': self.graph.degree(v.index)
            }
            
            # Add type based on prefix
            if v['name'].startswith('entity-'):
                node_data['type'] = 'entity'
            elif v['name'].startswith('chunk-'):
                node_data['type'] = 'passage'
            else:
                node_data['type'] = 'unknown'
                
            graph_data['nodes'].append(node_data)
            
        # Export edges
        for edge in self.graph.es:
            edge_data = {
                'source': self.graph.vs[edge.source]['name'],
                'target': self.graph.vs[edge.target]['name']
            }
            graph_data['edges'].append(edge_data)
            
        # Save to file
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(graph_data, f, indent=2, ensure_ascii=False)
            
        logger.info(f"Exported graph to {output_file}")
        
    def analyze_node_importance(self, top_k: int = 20):
        """Phân tích importance của nodes dựa trên degree centrality"""
        degrees = self.graph.degree()
        
        # Sort by degree
        node_importance = [(self.graph.vs[i]['name'], degrees[i]) 
                          for i in range(len(degrees))]
        node_importance.sort(key=lambda x: x[1], reverse=True)
        
        print(f"\nTop {top_k} Most Important Nodes (by degree):")
        print("-" * 80)
        
        for i, (node_name, degree) in enumerate(node_importance[:top_k], 1):
            node_type = 'Entity' if node_name.startswith('entity-') else 'Passage'
            print(f"{i:3}. [{node_type:7}] {node_name[:50]:50} | Degree: {degree:4}")
            
        return node_importance[:top_k]


# Helper function để sử dụng từ command line
def visualize_from_hipporag(hipporag_instance, 
                           query: Optional[str] = None,
                           output_dir: str = "./visualizations"):
    """
    Main function để visualize từ HippoRAG instance
    
    Parameters:
    -----------
    hipporag_instance: HippoRAG
        Instance đã được index
    query: str
        Nếu provided, visualize subgraph relevant với query
    output_dir: str
        Thư mục lưu outputs
    """
    os.makedirs(output_dir, exist_ok=True)
    
    visualizer = HippoRAGVisualizer(hipporag_instance)
    
    # Print statistics
    visualizer.print_statistics()
    
    # Analyze important nodes
    top_nodes = visualizer.analyze_node_importance(top_k=20)
    
    # Export full graph to JSON
    json_path = os.path.join(output_dir, "knowledge_graph.json")
    visualizer.export_graph_json(json_path)
    
    # If query provided, visualize relevant subgraph
    if query:
        logger.info(f"Visualizing subgraph for query: {query}")
        # TODO: Extract entities from query using NER
        # For now, use top nodes as example
        center_nodes = [node[0] for node in top_nodes[:5]]
        
        html_path = os.path.join(output_dir, "subgraph_interactive.html")
        png_path = os.path.join(output_dir, "subgraph.png")
        
        visualizer.visualize_subgraph(
            center_nodes=center_nodes,
            max_depth=2,
            output_file=html_path,
            interactive=True
        )
        
        visualizer.visualize_subgraph(
            center_nodes=center_nodes,
            max_depth=2,
            output_file=png_path,
            interactive=False
        )
    else:
        # Visualize overall graph structure (sample)
        import random
        
        all_nodes = [v['name'] for v in visualizer.graph.vs]
        sample_nodes = random.sample(all_nodes, min(10, len(all_nodes)))
        
        html_path = os.path.join(output_dir, "graph_sample.html")
        visualizer.visualize_subgraph(
            center_nodes=sample_nodes,
            max_depth=1,
            output_file=html_path,
            interactive=True
        )
    
    logger.info(f"✓ Visualizations saved to {output_dir}")
    

if __name__ == "__main__":
    print("HippoRAG Knowledge Graph Visualizer")
    print("=" * 60)
    print("Usage:")
    print("  from visualize_knowledge_graph import visualize_from_hipporag")
    print("  visualize_from_hipporag(hipporag_instance, query='your query')")
    print("=" * 60)
