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
        
        # Build node ID to readable name mapping
        self._build_node_name_mapping()
            
        # Statistics
        self.stats = self._compute_statistics()
        
    def _load_from_directory(self, working_dir: str):
        """Load graph và stores từ working directory"""
        from .embedding_store import EmbeddingStore
        
        graph_path = os.path.join(working_dir, "graph.pickle")
        
        if not os.path.exists(graph_path):
            raise FileNotFoundError(f"Graph file not found at {graph_path}")
            
        logger.info(f"Loading graph from {graph_path}")
        self.graph = ig.Graph.Read_Pickle(graph_path)
        
        # Load embedding stores
        try:
            # Dummy embedding model (chỉ để load data, không dùng để encode)
            class DummyEmbeddingModel:
                def batch_encode(self, texts):
                    return [[0.0] * 768] * len(texts)
            
            dummy_model = DummyEmbeddingModel()
            
            self.entity_store = EmbeddingStore(
                dummy_model,
                os.path.join(working_dir, "entity_embeddings"),
                32, 'entity'
            )
            self.chunk_store = EmbeddingStore(
                dummy_model,
                os.path.join(working_dir, "chunk_embeddings"),
                32, 'chunk'
            )
            self.fact_store = EmbeddingStore(
                dummy_model,
                os.path.join(working_dir, "fact_embeddings"),
                32, 'fact'
            )
            logger.info("Loaded embedding stores successfully")
        except Exception as e:
            logger.warning(f"Could not load embedding stores: {e}")
            self.entity_store = None
            self.chunk_store = None
            self.fact_store = None
    
    def _build_node_name_mapping(self):
        """Tạo mapping từ node ID sang tên readable"""
        self.node_id_to_readable_name = {}
        self.node_id_to_full_content = {}
        
        # Map entity nodes
        if self.entity_store:
            for entity_id in self.entity_store.get_all_ids():
                try:
                    row = self.entity_store.get_row(entity_id)
                    content = row['content']
                    # Lấy tên gốc (loại bỏ preprocessing nếu có)
                    readable_name = content[:50]  # Giới hạn 50 ký tự
                    self.node_id_to_readable_name[entity_id] = f"[Entity] {readable_name}"
                    self.node_id_to_full_content[entity_id] = content
                except Exception as e:
                    self.node_id_to_readable_name[entity_id] = entity_id[:20]
        
        # Map chunk nodes  
        if self.chunk_store:
            for chunk_id in self.chunk_store.get_all_ids():
                try:
                    row = self.chunk_store.get_row(chunk_id)
                    content = row['content']
                    # Lấy 100 ký tự đầu
                    preview = content[:100].replace('\n', ' ')
                    self.node_id_to_readable_name[chunk_id] = f"[Chunk] {preview}..."
                    self.node_id_to_full_content[chunk_id] = content
                except Exception as e:
                    self.node_id_to_readable_name[chunk_id] = chunk_id[:20]
        
        logger.info(f"Built node name mapping for {len(self.node_id_to_readable_name)} nodes")
    
    def get_readable_node_name(self, node_id: str, max_length: int = 60) -> str:
        """Lấy tên readable của node"""
        if node_id in self.node_id_to_readable_name:
            name = self.node_id_to_readable_name[node_id]
            if len(name) > max_length:
                return name[:max_length] + "..."
            return name
        return node_id[:20] + "..."
    
    def extract_query_relevant_nodes(self, query_solution) -> Tuple[Set[str], Set[Tuple[str, str]]]:
        """
        Extract nodes và edges relevant với query từ QuerySolution
        
        Parameters:
        -----------
        query_solution: QuerySolution hoặc dict
            Query solution từ HippoRAG.qa() hoặc similar structure
            
        Returns:
        --------
        Tuple[Set[str], Set[Tuple[str, str]]]:
            (highlight_nodes, highlight_edges)
            - highlight_nodes: Set các node IDs relevant với query
            - highlight_edges: Set các edge tuples relevant với query
        """
        highlight_nodes = set()
        highlight_edges = set()
        
        # Extract from query_solution structure
        if hasattr(query_solution, '__dict__'):
            solution_dict = query_solution.__dict__
        else:
            solution_dict = query_solution
            
        # 1. Extract từ named_entities (entities trong query)
        if 'named_entities' in solution_dict:
            for entity in solution_dict['named_entities']:
                if isinstance(entity, str):
                    highlight_nodes.add(entity)
                elif isinstance(entity, dict) and 'id' in entity:
                    highlight_nodes.add(entity['id'])
        
        # 2. Extract từ extracted_passages (chunks được retrieve)
        if 'extracted_passages' in solution_dict:
            passages = solution_dict['extracted_passages']
            if isinstance(passages, list):
                for passage in passages:
                    if isinstance(passage, str):
                        highlight_nodes.add(passage)
                    elif isinstance(passage, dict):
                        if 'id' in passage:
                            highlight_nodes.add(passage['id'])
                        if 'chunk_id' in passage:
                            highlight_nodes.add(passage['chunk_id'])
        
        # 3. Extract từ retrieved_docs (similar to passages)
        if 'retrieved_docs' in solution_dict:
            for doc in solution_dict['retrieved_docs']:
                if isinstance(doc, str):
                    highlight_nodes.add(doc)
                elif isinstance(doc, dict) and 'id' in doc:
                    highlight_nodes.add(doc['id'])
        
        # 4. Extract edges connecting highlighted nodes
        for node in highlight_nodes:
            try:
                node_idx = self.graph.vs.find(name=node).index
                # Get all edges connected to this node
                incident_edges = self.graph.incident(node_idx)
                for edge_idx in incident_edges:
                    edge = self.graph.es[edge_idx]
                    source = self.graph.vs[edge.source]['name']
                    target = self.graph.vs[edge.target]['name']
                    # Only highlight if both nodes are in highlight set
                    if source in highlight_nodes and target in highlight_nodes:
                        highlight_edges.add((source, target))
            except ValueError:
                # Node không tồn tại trong graph
                continue
        
        logger.info(f"Extracted {len(highlight_nodes)} relevant nodes and {len(highlight_edges)} relevant edges from query")
        return highlight_nodes, highlight_edges
        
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
                          layout: str = 'kamada_kawai',
                          highlight_nodes: Optional[Set[str]] = None,
                          highlight_edges: Optional[Set[Tuple[str, str]]] = None):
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
        highlight_nodes: Set[str]
            Set các node IDs để highlight (cho query-relevant nodes)
        highlight_edges: Set[Tuple[str, str]]
            Set các edge tuples để highlight
        """
        # Get subgraph
        node_indices = self._get_neighborhood(center_nodes, max_depth)
        subgraph = self.graph.subgraph(node_indices)
        
        logger.info(f"Subgraph: {len(node_indices)} nodes, {subgraph.ecount()} edges")
        
        if interactive and PLOTLY_AVAILABLE:
            self._visualize_interactive_plotly(
                subgraph, center_nodes, output_file, layout,
                highlight_nodes, highlight_edges
            )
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
                             layout: str,
                             highlight_nodes: Optional[Set[str]] = None,
                             highlight_edges: Optional[Set[Tuple[str, str]]] = None):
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
            
        # Initialize highlight sets if None
        if highlight_nodes is None:
            highlight_nodes = set()
        if highlight_edges is None:
            highlight_edges = set()
            
        # Determine node types và colors
        node_colors = []
        node_sizes = []
        
        for node in nx_graph.nodes():
            # Check if highlighted (query-relevant)
            if node in highlight_nodes:
                color = '#FFD700'  # Gold for query-relevant
                size = 1500
            # Highlight center nodes
            elif node in center_nodes:
                color = '#FFA500'  # Orange for center
                size = 1300
            # Determine if entity or passage based on naming convention
            elif node.startswith('entity-'):
                color = '#FF6B6B'  # Red for entities
                size = 800
            elif node.startswith('chunk-'):
                color = '#4ECDC4'  # Teal for passages
                size = 1200
            else:
                color = '#95E1D3'  # Light green for other
                size = 600
                
            node_colors.append(color)
            node_sizes.append(size)
            
        # Separate regular and highlighted edges
        regular_edges = []
        highlighted_edges = []
        for edge in nx_graph.edges():
            if edge in highlight_edges or (edge[1], edge[0]) in highlight_edges:
                highlighted_edges.append(edge)
            else:
                regular_edges.append(edge)
            
        # Draw network - regular edges first
        nx.draw_networkx_edges(nx_graph, pos,
                              edgelist=regular_edges,
                              edge_color='gray',
                              alpha=0.3,
                              arrows=True,
                              arrowsize=10,
                              ax=ax)
        
        # Draw highlighted edges
        if highlighted_edges:
            nx.draw_networkx_edges(nx_graph, pos,
                                  edgelist=highlighted_edges,
                                  edge_color='#FFD700',
                                  alpha=0.8,
                                  width=2.0,
                                  arrows=True,
                                  arrowsize=15,
                                  ax=ax)
        
        # Draw nodes on top
        nx.draw_networkx_nodes(nx_graph, pos, 
                              node_color=node_colors,
                              node_size=node_sizes,
                              alpha=0.8,
                              ax=ax)
        
        # Draw labels for important nodes
        labels = {}
        for node in nx_graph.nodes():
            if node in center_nodes or node in highlight_nodes or nx_graph.degree(node) > 5:
                # Use readable name if available
                readable_name = self.get_readable_node_name(node, max_length=25)
                labels[node] = readable_name
                
        nx.draw_networkx_labels(nx_graph, pos, labels,
                               font_size=8,
                               font_weight='bold',
                               ax=ax)
        
        # Legend
        entity_patch = mpatches.Patch(color='#FF6B6B', label='Entities')
        passage_patch = mpatches.Patch(color='#4ECDC4', label='Passages')
        center_patch = mpatches.Patch(color='#FFA500', label='Center Nodes')
        highlight_patch = mpatches.Patch(color='#FFD700', label='Query-Relevant')
        ax.legend(handles=[entity_patch, passage_patch, center_patch, highlight_patch], 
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
                                     layout: str,
                                     highlight_nodes: Optional[Set[str]] = None,
                                     highlight_edges: Optional[Set[Tuple[str, str]]] = None):
        """Tạo interactive visualization với Plotly - Support large graphs"""
        # Get layout
        logger.info(f"Computing layout for {graph.vcount()} nodes...")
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
        edge_widths = []
        edge_colors = []
        edge_hover_text = []
        
        for edge in graph.es:
            source = graph.vs[edge.source]['name']
            target = graph.vs[edge.target]['name']
            
            x0, y0 = coords[source]
            x1, y1 = coords[target]
            
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])
            
            # Check if edge is highlighted
            is_highlighted = False
            if highlight_edges:
                if (source, target) in highlight_edges or (target, source) in highlight_edges:
                    is_highlighted = True
            
            # Edge weight/color
            weight = edge.get('weight', 1.0)
            if is_highlighted:
                edge_colors.extend(['#FF0000', '#FF0000', None])  # Red for highlighted
                edge_widths.extend([3, 3, None])
            else:
                edge_colors.extend(['#888', '#888', None])
                edge_widths.extend([weight * 0.5, weight * 0.5, None])
            
            # Hover info
            source_name = self.get_readable_node_name(source, 40)
            target_name = self.get_readable_node_name(target, 40)
            hover_info = f"{source_name} → {target_name}<br>Weight: {weight:.2f}"
            edge_hover_text.append(hover_info)
            
        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            line=dict(width=0.5, color='#888'),
            hoverinfo='none',
            mode='lines',
            name='Edges',
            showlegend=False
        )
        
        # Create nodes trace
        node_x = []
        node_y = []
        node_text = []
        node_hover_text = []
        node_color = []
        node_size = []
        
        for v in graph.vs:
            name = v['name']
            x, y = coords[name]
            
            node_x.append(x)
            node_y.append(y)
            
            # Readable name
            readable_name = self.get_readable_node_name(name, 60)
            node_text.append(readable_name)
            
            # Node info
            degree = graph.degree(v.index)
            full_content = self.node_id_to_full_content.get(name, name)
            
            hover_info = f"<b>{readable_name}</b><br>"
            hover_info += f"Degree: {degree}<br>"
            hover_info += f"Type: {'Entity' if name.startswith('entity-') else 'Chunk'}<br>"
            hover_info += f"Content: {full_content[:200]}..."
            node_hover_text.append(hover_info)
            
            # Check if node is highlighted
            is_highlighted = highlight_nodes and name in highlight_nodes
            is_center = name in center_nodes
            
            # Color based on type and highlight status
            if is_highlighted:
                color = '#FFD700'  # Gold for query-relevant
                size = 25
            elif is_center:
                color = '#FF6B6B'  # Red for center
                size = 20
            elif name.startswith('entity-'):
                color = '#4ECDC4'  # Teal for entities
                size = 12
            elif name.startswith('chunk-'):
                color = '#95E1D3'  # Light green for chunks
                size = 15
            else:
                color = '#E0E0E0'  # Gray for other
                size = 10
                
            node_color.append(color)
            node_size.append(size)
            
        node_trace = go.Scatter(
            x=node_x, y=node_y,
            mode='markers+text',
            hoverinfo='text',
            text=node_text,
            hovertext=node_hover_text,
            textposition="top center",
            textfont=dict(size=8),
            marker=dict(
                size=node_size,
                color=node_color,
                line=dict(width=1, color='white'),
                opacity=0.9
            ),
            name='Nodes',
            showlegend=False
        )
        
        # Create figure với zoom/pan support
        fig = go.Figure(data=[edge_trace, node_trace],
                       layout=go.Layout(
                           title=dict(
                               text=f'HippoRAG Knowledge Graph<br>{graph.vcount()} nodes, {graph.ecount()} edges',
                               x=0.5,
                               xanchor='center'
                           ),
                           titlefont_size=16,
                           showlegend=True,
                           hovermode='closest',
                           margin=dict(b=20, l=5, r=5, t=60),
                           xaxis=dict(
                               showgrid=False, 
                               zeroline=False, 
                               showticklabels=False,
                               # Enable zoom
                               fixedrange=False
                           ),
                           yaxis=dict(
                               showgrid=False, 
                               zeroline=False, 
                               showticklabels=False,
                               # Enable zoom
                               fixedrange=False
                           ),
                           plot_bgcolor='white',
                           height=900,
                           # Add modebar buttons for better interaction
                           modebar=dict(
                               orientation='h',
                               bgcolor='rgba(255,255,255,0.7)'
                           ),
                           # Enable dragmode for panning
                           dragmode='pan'
                       ))
        
        # Add legend
        fig.add_trace(go.Scatter(
            x=[None], y=[None],
            mode='markers',
            marker=dict(size=10, color='#4ECDC4'),
            showlegend=True,
            name='Entity Nodes'
        ))
        fig.add_trace(go.Scatter(
            x=[None], y=[None],
            mode='markers',
            marker=dict(size=10, color='#95E1D3'),
            showlegend=True,
            name='Chunk Nodes'
        ))
        fig.add_trace(go.Scatter(
            x=[None], y=[None],
            mode='markers',
            marker=dict(size=10, color='#FFD700'),
            showlegend=True,
            name='Query-Relevant'
        ))
        
        # Update config for better large graph handling
        config = {
            'scrollZoom': True,  # Enable scroll to zoom
            'displayModeBar': True,
            'displaylogo': False,
            'modeBarButtonsToAdd': ['drawopenpath', 'eraseshape'],
            'toImageButtonOptions': {
                'format': 'png',
                'filename': 'hipporag_graph',
                'height': 1200,
                'width': 1600,
                'scale': 2
            }
        }
        
        if output_file:
            if not output_file.endswith('.html'):
                output_file += '.html'
            fig.write_html(output_file, config=config)
            logger.info(f"Saved interactive visualization to {output_file}")
            logger.info(f"  🔍 Use scroll wheel to zoom in/out")
            logger.info(f"  ✋ Click and drag to pan")
            logger.info(f"  🖱️ Hover over nodes/edges for details")
        else:
            fig.show(config=config)
            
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
                           query_solution = None,
                           output_dir: str = "./visualizations"):
    """
    Main function để visualize từ HippoRAG instance
    
    Parameters:
    -----------
    hipporag_instance: HippoRAG
        Instance đã được index
    query: str
        Nếu provided, visualize subgraph relevant với query
    query_solution: QuerySolution hoặc dict
        Nếu provided, highlight nodes/edges relevant với query từ solution
    output_dir: str
        Thư mục lưu outputs
        
    Examples:
    ---------
    # Visualize query với highlighting
    >>> solution = hipporag.qa(query)
    >>> visualize_from_hipporag(hipporag, query=query, query_solution=solution)
    
    # Visualize without query
    >>> visualize_from_hipporag(hipporag)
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
    
    # Extract highlight info from query_solution if provided
    highlight_nodes = None
    highlight_edges = None
    if query_solution:
        highlight_nodes, highlight_edges = visualizer.extract_query_relevant_nodes(query_solution)
        logger.info(f"Highlighting {len(highlight_nodes)} nodes and {len(highlight_edges)} edges from query solution")
    
    # If query provided, visualize relevant subgraph
    if query or query_solution:
        logger.info(f"Visualizing subgraph for query: {query}")
        
        # Determine center nodes
        if highlight_nodes:
            # Use highlighted nodes as centers
            center_nodes = list(highlight_nodes)[:10]  # Limit to 10 centers
        else:
            # Fallback to top nodes
            center_nodes = [node[0] for node in top_nodes[:5]]
        
        html_path = os.path.join(output_dir, "subgraph_interactive.html")
        png_path = os.path.join(output_dir, "subgraph.png")
        
        visualizer.visualize_subgraph(
            center_nodes=center_nodes,
            max_depth=2,
            output_file=html_path,
            interactive=True,
            highlight_nodes=highlight_nodes,
            highlight_edges=highlight_edges
        )
        
        visualizer.visualize_subgraph(
            center_nodes=center_nodes,
            max_depth=2,
            output_file=png_path,
            interactive=False,
            highlight_nodes=highlight_nodes,
            highlight_edges=highlight_edges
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
