# HippoRAG Knowledge Graph Visualization

Công cụ visualization cho Knowledge Graph được tạo ra bởi HippoRAG### 4. Load từ pre-indexed data

Nếu bạn đã có graph được save trước đó:

```python
# Load từ directory có embedding stores và graph
visualizer = HippoRAGVisualizer.from_directory("./outputs/musique")

visualizer.print_statistics()
visualizer.analyze_node_importance()

# Với large graphs (4000+ nodes), luôn dùng subgraph
top_nodes = visualizer.analyze_node_importance(top_k=10)
center_nodes = [node[0] for node in top_nodes[:3]]

visualizer.visualize_subgraph(
    center_nodes=center_nodes,
    max_depth=1,  # Keep depth small cho large graphs
    output_file='./large_graph_sample.html',
    interactive=True
)
```

**⚠️ Lưu ý với large graphs:**
- KHÔNG visualize full graph (4000+ nodes sẽ rất chậm)
- Luôn sử dụng `visualize_subgraph()` với `max_depth=1` hoặc `2`
- Interactive HTML hỗ trợ scroll zoom và pan để navigate
- Focus vào query-relevant subgraphs thay vì toàn bộ graphtừ hàm `index()` trong `HippoRAG.py`.

## 🎯 Mục đích

Visualize và phân tích knowledge graph bao gồm:
- **Entities** (phrase nodes): Các thực thể được trích xuất từ documents
- **Passages** (chunk nodes): Các đoạn văn bản gốc
- **Facts** (triples): Các mối quan hệ (subject, predicate, object)
- **Edges**: Kết nối giữa entities, passages, và synonymy relationships

## 📦 Cài đặt

### Yêu cầu bổ sung

```bash
pip install plotly networkx matplotlib
```

Các dependencies chính của HippoRAG đã bao gồm: `python-igraph`, `numpy`, `scipy`

## 🚀 Cách sử dụng

### 1. Sử dụng cơ bản

```python
from hipporag import HippoRAG
from visualize_knowledge_graph import visualize_from_hipporag

# Tạo và index documents
hippo = HippoRAG(save_dir="./outputs")
docs = [
    "Thomas researches Alzheimer's at Stanford.",
    "Alzheimer's affects memory and cognition.",
    # ... more documents
]
hippo.index(docs)

# Visualize knowledge graph
visualize_from_hipporag(
    hippo,
    query="Alzheimer's research",
    output_dir="./visualizations"
)
```

### 2. Visualization nâng cao

```python
from visualize_knowledge_graph import HippoRAGVisualizer

# Tạo visualizer
visualizer = HippoRAGVisualizer(hippo)

# In statistics
visualizer.print_statistics()

# Phân tích important nodes
top_nodes = visualizer.analyze_node_importance(top_k=20)

# Visualize subgraph xung quanh specific nodes
visualizer.visualize_subgraph(
    center_nodes=['entity-thomas', 'chunk-alzheimers'],
    max_depth=2,
    output_file='./viz/subgraph.html',
    interactive=True,
    layout='kamada_kawai'  # hoặc 'fr', 'circle'
)

# Export graph structure
visualizer.export_graph_json('./viz/graph.json')
```

### 3. Query-focused visualization với highlighting

**Mới!** Highlight nodes/edges relevant với query:

```python
# Execute query
query = "How does Alzheimer's affect the hippocampus?"
query_solution = hippo.qa(query)

# Visualize với highlighting
visualize_from_hipporag(
    hippo,
    query=query,
    query_solution=query_solution,  # Pass solution để highlight
    output_dir="./query_viz"
)

# Hoặc manual highlighting
highlight_nodes, highlight_edges = visualizer.extract_query_relevant_nodes(query_solution)
visualizer.visualize_subgraph(
    center_nodes=list(highlight_nodes)[:10],
    max_depth=2,
    output_file='./viz/query_graph.html',
    interactive=True,
    highlight_nodes=highlight_nodes,  # Gold color
    highlight_edges=highlight_edges   # Bold gold edges
)
```

**Features:**
- 🎨 Gold-colored nodes/edges cho query-relevant items
- 🔍 Readable Vietnamese/English names thay vì hash IDs
- 🖱️ Scroll zoom và drag pan cho large graphs
- 📊 Edge weights displayed in hover text
- 💡 Full content preview in node hover

### 4. Load từ pre-indexed data

Nếu bạn đã có graph được save trước đó:

```python
visualizer = HippoRAGVisualizer(
    working_dir="./outputs/gpt-4_text-embedding-ada-002"
)

visualizer.print_statistics()
visualizer.analyze_node_importance()
```

## 🎨 Outputs

### Interactive HTML
- **Subgraph visualization**: Hiển thị entities và relationships xung quanh center nodes
- **Hover info**: Chi tiết về mỗi node (readable name, degree, full content preview)
- **Interactive**: Scroll zoom, drag pan để explore large graphs
- **Edge weights**: Hiển thị trong hover text và line width
- **Query highlighting**: Gold color cho query-relevant nodes/edges

### Static PNG
- **High-resolution**: DPI 300 cho publication quality
- **Color-coded**: 
  - 🔴 Red: Entity nodes
  - 🔷 Teal: Passage nodes  
  - 🟠 Orange: Center nodes
  - 🟡 Gold: Query-relevant highlighted nodes
- **Edge highlighting**: Bold gold edges cho query-relevant connections

### JSON Export
```json
{
  "nodes": [
    {
      "id": "entity-thomas",
      "type": "entity",
      "degree": 5
    },
    ...
  ],
  "edges": [
    {
      "source": "entity-thomas",
      "target": "entity-stanford"
    },
    ...
  ],
  "statistics": {
    "num_nodes": 150,
    "num_edges": 423
  }
}
```

## 📊 Phân tích Graph

### Statistics
```python
visualizer.print_statistics()
```
Output:
```
============================================================
HIPPORAG KNOWLEDGE GRAPH STATISTICS
============================================================
Num Nodes................................ 150
Num Edges................................ 423
Is Directed.............................. True
Num Entities............................. 85
Num Passages............................. 65
Num Facts................................ 312
============================================================
```

### Node Importance
```python
top_nodes = visualizer.analyze_node_importance(top_k=10)
```
Sắp xếp nodes theo degree centrality (số lượng connections).

## 🎬 Demo Scripts

### Quick Demo
```bash
python demo_visualization.py
```

Chọn từ menu:
1. **Basic Visualization** - Index sample docs và visualize
2. **Custom Visualization** - Advanced options
3. **Analysis Only** - Statistics without visualization
4. **Query-Focused** - Visualize subgraph relevant với query
5. **Run All** - Chạy tất cả demos

## 📁 Cấu trúc Code

### `visualize_knowledge_graph.py`
Main visualization module:
- `HippoRAGVisualizer`: Class chính cho visualization
- `visualize_from_hipporag()`: Helper function để quick visualization
- Support cho matplotlib (static) và plotly (interactive)

### `demo_visualization.py`
Demo scripts với 4 use cases:
1. Basic usage
2. Custom options
3. Analysis only
4. Query-focused visualization

## 🔧 Layout Options

Có thể chọn layout algorithm:

- `'kamada_kawai'`: Force-directed, good for small-medium graphs
- `'fr'` (Fruchterman-Reingold): Another force-directed
- `'circle'`: Circular layout
- `'tree'`: Hierarchical tree layout

```python
visualizer.visualize_subgraph(
    center_nodes=nodes,
    layout='fr'  # Change this
)
```

## 🎯 Use Cases

### 1. Debug Knowledge Graph
Kiểm tra xem entities và relationships có được extract đúng không:
```python
visualizer = HippoRAGVisualizer(hippo)
visualizer.print_statistics()
top_nodes = visualizer.analyze_node_importance()
```

### 2. Explore Query Results
Visualize subgraph relevant với một query:
```python
results = hippo.retrieve([query])
# Extract entities from results
visualize_from_hipporag(hippo, query=query)
```

### 3. Export for External Analysis
Export graph structure để analyze với tools khác:
```python
visualizer.export_graph_json('graph.json')
# Import vào Gephi, Cytoscape, etc.
```

### 4. Publication Figures
Tạo high-quality figures cho papers:
```python
visualizer.visualize_subgraph(
    center_nodes=important_nodes,
    output_file='figure.png',
    interactive=False,
    layout='kamada_kawai'
)
```

## 🔍 Cách hoạt động

### Từ hàm `index()` trong HippoRAG:

1. **Documents → Chunks**: Text được chia thành chunks
2. **OpenIE**: Extract entities và triples từ mỗi chunk
3. **Graph Construction**:
   - Tạo entity nodes từ extracted entities
   - Tạo passage nodes từ chunks
   - Tạo fact edges từ triples
   - Add passage edges (entity ↔ chunk)
   - Add synonymy edges (similar entities)
4. **Storage**: Graph được save dưới dạng igraph pickle

### Visualizer:

1. **Load Graph**: Load igraph object từ pickle file
2. **Extract Info**: Get node types, degrees, coordinates
3. **Layout**: Apply layout algorithm (kamada-kawai, FR, etc.)
4. **Render**:
   - **Matplotlib**: Static PNG/PDF
   - **Plotly**: Interactive HTML
5. **Export**: JSON structure cho external tools

## 💡 Tips

### Performance
- Với large graphs (>1000 nodes), visualize subgraph thay vì full graph
- Use `max_depth=1` or `2` để limit subgraph size
- Static visualization (matplotlib) nhanh hơn interactive (plotly)

### Customization
- Modify colors trong `_visualize_matplotlib()` hoặc `_visualize_interactive_plotly()`
- Add custom node/edge attributes
- Implement custom layout algorithms

### Debugging
- Check `graph.pickle` file có tồn tại trong working_dir
- Verify embedding stores được load đúng
- Use `print_statistics()` để check graph structure

## 🐛 Troubleshooting

**Q: "Graph file not found"**
- Đảm bảo đã chạy `hippo.index(docs)` trước
- Check working_dir path đúng

**Q: "Plotly not available"**
- Install: `pip install plotly`
- Hoặc dùng `interactive=False` để dùng matplotlib

**Q: "Empty visualization"**
- Check center_nodes có valid không
- Increase max_depth
- Verify graph có nodes

## 📚 Resources

- [HippoRAG Paper](https://arxiv.org/abs/2405.14831)
- [igraph Documentation](https://igraph.org/python/)
- [Plotly Graph Documentation](https://plotly.com/python/network-graphs/)
- [NetworkX](https://networkx.org/)

## 🤝 Contributing

Contributions welcome! Ideas:
- [ ] 3D visualization
- [ ] Time-series graph evolution
- [ ] Community detection visualization
- [ ] Path visualization between nodes
- [ ] Integration với Neo4j
- [ ] Real-time updates

## 📝 License

Follows HippoRAG's license (MIT).

---

**Tạo bởi**: Visualization tool for HippoRAG Knowledge Graph  
**Base**: `index()` function trong `src/hipporag/HippoRAG.py`  
**Date**: 2025
