"""
Demo Script: Visualize HippoRAG Knowledge Graph
Xuất phát từ hàm index() trong HippoRAG.py

Cách chạy:
1. Đảm bảo đã index documents với HippoRAG
2. python demo_visualization.py
"""

import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from hipporag import HippoRAG
from visualize_knowledge_graph import visualize_from_hipporag, HippoRAGVisualizer


def demo_basic_visualization():
    """Demo cơ bản: Load một HippoRAG instance và visualize"""
    
    print("\n" + "="*80)
    print("DEMO 1: Basic Visualization from Existing HippoRAG")
    print("="*80 + "\n")
    
    # Example: Tạo HippoRAG instance và index một số documents
    sample_docs = [
        "Thomas researches Alzheimer's disease at Stanford University.",
        "Alzheimer's is a neurodegenerative disease affecting memory.",
        "Stanford employs many researchers studying neurological conditions.",
        "Memory loss is a key symptom of Alzheimer's disease.",
        "The hippocampus plays a crucial role in memory formation."
    ]
    
    print("📄 Indexing sample documents...")
    print(f"   Number of documents: {len(sample_docs)}")
    
    # Initialize HippoRAG (sử dụng config mặc định)
    hippo = HippoRAG(save_dir="./demo_output")
    
    # Index documents
    hippo.index(sample_docs)
    
    print("\n✓ Indexing completed!")
    
    # Visualize
    print("\n📊 Creating visualizations...")
    visualize_from_hipporag(
        hippo, 
        query="Alzheimer's disease research",
        output_dir="./demo_visualizations"
    )
    
    print("\n✓ Demo completed! Check ./demo_visualizations/ for outputs")


def demo_custom_visualization():
    """Demo nâng cao: Custom visualization options"""
    
    print("\n" + "="*80)
    print("DEMO 2: Custom Visualization with Specific Nodes")
    print("="*80 + "\n")
    
    # Load existing HippoRAG from working directory
    # Giả sử bạn đã có một working directory từ việc index trước đó
    working_dir = "./outputs/gpt-4o-mini_text-embedding-3-small"  # Ví dụ path
    
    if not os.path.exists(working_dir):
        print(f"⚠ Working directory not found: {working_dir}")
        print("  Please run demo_basic_visualization() first or provide valid path")
        return
    
    # Create visualizer
    try:
        visualizer = HippoRAGVisualizer(working_dir=working_dir)
        
        # Print statistics
        visualizer.print_statistics()
        
        # Analyze node importance
        print("\n🔍 Analyzing node importance...")
        top_nodes = visualizer.analyze_node_importance(top_k=15)
        
        # Export to JSON
        print("\n💾 Exporting graph to JSON...")
        visualizer.export_graph_json("./demo_visualizations/full_graph.json")
        
        # Visualize subgraph around top nodes
        print("\n🎨 Creating focused visualization...")
        center_nodes = [node[0] for node in top_nodes[:3]]
        
        visualizer.visualize_subgraph(
            center_nodes=center_nodes,
            max_depth=2,
            output_file="./demo_visualizations/focused_view.html",
            interactive=True,
            layout='fr'  # Force-directed layout
        )
        
        print("\n✓ Custom visualization completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


def demo_analysis_only():
    """Demo phân tích: Chỉ analyze graph mà không visualize"""
    
    print("\n" + "="*80)
    print("DEMO 3: Graph Analysis Only")
    print("="*80 + "\n")
    
    # Sử dụng HippoRAG instance đã có
    working_dir = "./demo_output/gpt-4o-mini_text-embedding-3-small"
    
    if not os.path.exists(working_dir):
        print("⚠ Please run demo_basic_visualization() first")
        return
    
    try:
        visualizer = HippoRAGVisualizer(working_dir=working_dir)
        
        # Statistics
        visualizer.print_statistics()
        
        # Top nodes
        print("\n🏆 Most Connected Nodes:")
        top_nodes = visualizer.analyze_node_importance(top_k=10)
        
        # Export graph structure
        print("\n💾 Exporting graph structure...")
        visualizer.export_graph_json("./demo_visualizations/graph_structure.json")
        
        print("\n✓ Analysis completed!")
        print("  Check graph_structure.json for detailed graph data")
        
    except Exception as e:
        print(f"❌ Error: {e}")


def demo_query_focused():
    """Demo visualization tập trung vào một query cụ thể"""
    
    print("\n" + "="*80)
    print("DEMO 4: Query-Focused Visualization")
    print("="*80 + "\n")
    
    # Load HippoRAG
    working_dir = "./demo_output/gpt-4o-mini_text-embedding-3-small"
    
    if not os.path.exists(working_dir):
        print("⚠ Please run demo_basic_visualization() first")
        return
    
    try:
        from hipporag import HippoRAG
        
        # Load existing HippoRAG
        hippo = HippoRAG(save_dir="./demo_output")
        
        # Query
        query = "What is the relationship between hippocampus and memory?"
        
        print(f"🔍 Query: {query}")
        print("\n📊 Retrieving relevant subgraph...")
        
        # Retrieve documents (this will identify relevant nodes)
        results = hippo.retrieve([query], num_to_retrieve=5)
        
        # Get entities from results
        # TODO: Extract actual entities from retrieval results
        
        # For now, visualize top nodes
        visualizer = HippoRAGVisualizer(hippo)
        top_nodes = visualizer.analyze_node_importance(top_k=20)
        
        # Filter for query-relevant nodes (simplified)
        query_terms = query.lower().split()
        relevant_nodes = []
        
        for node_name, _ in top_nodes:
            node_text = node_name.lower()
            if any(term in node_text for term in query_terms if len(term) > 3):
                relevant_nodes.append(node_name)
                if len(relevant_nodes) >= 5:
                    break
        
        if not relevant_nodes:
            relevant_nodes = [n[0] for n in top_nodes[:5]]
        
        print(f"\n🎯 Visualizing subgraph around {len(relevant_nodes)} relevant nodes")
        
        visualizer.visualize_subgraph(
            center_nodes=relevant_nodes,
            max_depth=2,
            output_file="./demo_visualizations/query_focused.html",
            interactive=True
        )
        
        print("\n✓ Query-focused visualization created!")
        print(f"  Open ./demo_visualizations/query_focused.html to explore")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Main demo runner"""
    
    print("\n" + "="*80)
    print(" "*20 + "HippoRAG Knowledge Graph Visualization Demo")
    print("="*80)
    
    print("\nAvailable demos:")
    print("  1. Basic Visualization - Index & visualize sample documents")
    print("  2. Custom Visualization - Advanced options & layouts")
    print("  3. Analysis Only - Statistics without visualization")
    print("  4. Query-Focused - Visualize relevant subgraph for a query")
    print("  5. Run All Demos")
    print("  0. Exit")
    
    choice = input("\nSelect demo (0-5): ").strip()
    
    if choice == '1':
        demo_basic_visualization()
    elif choice == '2':
        demo_custom_visualization()
    elif choice == '3':
        demo_analysis_only()
    elif choice == '4':
        demo_query_focused()
    elif choice == '5':
        print("\n🚀 Running all demos...")
        demo_basic_visualization()
        demo_custom_visualization()
        demo_analysis_only()
        demo_query_focused()
        print("\n✓ All demos completed!")
    elif choice == '0':
        print("Goodbye!")
        return
    else:
        print("❌ Invalid choice")
    
    print("\n" + "="*80)
    print("Demo session completed!")
    print("="*80 + "\n")


if __name__ == "__main__":
    # Tạo output directories
    os.makedirs("./demo_visualizations", exist_ok=True)
    os.makedirs("./demo_output", exist_ok=True)
    
    main()
