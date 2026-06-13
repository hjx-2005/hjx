from flask import Flask, render_template_string
from pymongo import MongoClient
import json
import random

app = Flask(__name__)

# Connect to MongoDB
client = MongoClient('mongodb://localhost:27017/')
db = client['hotpotqa']

# Color config
LEVEL_COLORS = {
    'easy': '#90EE90',
    'medium': '#FFD700',
    'hard': '#FF6B6B'
}

NODE_COLORS = {
    'question': '#E74C3C',
    'paragraph': '#F39C12',
    'answer': '#27AE60'
}

def get_sample_data(collection, n, q_type):
    pipeline = [
        {"$match": {"type": q_type}},
        {"$sample": {"size": n}}
    ]
    return list(db[collection].aggregate(pipeline))

def get_test_cases(n=20):
    """Get random test cases from validation set"""
    pipeline = [{"$sample": {"size": n}}]
    return list(db['validation'].aggregate(pipeline))

def build_graph_data(data):
    """Build nodes and edges for visualization"""
    nodes = []
    edges = []
    
    for doc in data:
        q_id = "Q_" + str(doc['_id'])
        
        # Question node
        q_label = doc['question'][:50] + '...' if len(doc['question']) > 50 else doc['question']
        nodes.append({
            'id': q_id,
            'label': q_label,
            'title': "Question: " + doc['question'] + "\nType: " + doc['type'] + "\nLevel: " + doc['level'],
            'color': NODE_COLORS['question'],
            'size': 25,
            'shape': 'box'
        })
        
        # Supporting facts
        sf = doc.get('supporting_facts', {})
        titles = sf.get('title', []) if isinstance(sf, dict) else []
        
        prev_node = q_id
        
        for i, title in enumerate(titles[:2]):
            p_id = "P_" + str(doc['_id']) + "_" + str(i)
            p_title = str(title)[:30] + '...' if len(str(title)) > 30 else str(title)
            
            nodes.append({
                'id': p_id,
                'label': p_title,
                'title': "Paragraph: " + str(title),
                'color': NODE_COLORS['paragraph'],
                'size': 20,
                'shape': 'ellipse'
            })
            
            edge_color = LEVEL_COLORS.get(doc['level'], '#95A5A6')
            edges.append({
                'from': prev_node,
                'to': p_id,
                'color': edge_color,
                'width': 2,
                'title': "Hop " + str(i+1) + " (" + doc['level'] + ")"
            })
            prev_node = p_id
        
        # Answer node
        a_id = "A_" + str(doc['_id'])
        a_label = doc['answer'][:30] + '...' if len(doc['answer']) > 30 else doc['answer']
        
        nodes.append({
            'id': a_id,
            'label': a_label,
            'title': "Answer: " + doc['answer'],
            'color': NODE_COLORS['answer'],
            'size': 22,
            'shape': 'diamond'
        })
        
        edge_color = LEVEL_COLORS.get(doc['level'], '#95A5A6')
        edges.append({
            'from': prev_node,
            'to': a_id,
            'color': edge_color,
            'width': 2,
            'title': "Answer (" + doc['level'] + ")"
        })
    
    return nodes, edges

def build_single_graph_data(doc):
    """Build nodes and edges for a single document"""
    nodes = []
    edges = []
    
    q_id = "Q_" + str(doc['_id'])
    
    # Question node
    q_label = doc['question'][:60] + '...' if len(doc['question']) > 60 else doc['question']
    nodes.append({
        'id': q_id,
        'label': q_label,
        'title': "Question: " + doc['question'],
        'color': NODE_COLORS['question'],
        'size': 30,
        'shape': 'box'
    })
    
    # Supporting facts
    sf = doc.get('supporting_facts', {})
    titles = sf.get('title', []) if isinstance(sf, dict) else []
    sent_ids = sf.get('sent_id', []) if isinstance(sf, dict) else []
    
    # Context for full text
    context = doc.get('context', {})
    ctx_titles = context.get('title', []) if isinstance(context, dict) else []
    ctx_sentences = context.get('sentences', []) if isinstance(context, dict) else []
    
    prev_node = q_id
    
    for i, title in enumerate(titles[:2]):
        p_id = "P_" + str(doc['_id']) + "_" + str(i)
        p_title = str(title)[:40] + '...' if len(str(title)) > 40 else str(title)
        
        # Get full paragraph text
        full_text = ""
        for j, ct in enumerate(ctx_titles):
            if ct == title:
                if j < len(ctx_sentences):
                    sentences = ctx_sentences[j]
                    if isinstance(sentences, list):
                        full_text = " ".join(str(s) for s in sentences)
                    else:
                        full_text = str(sentences)
                break
        
        nodes.append({
            'id': p_id,
            'label': p_title,
            'title': "Paragraph: " + str(title) + "\n\nFull Text: " + full_text[:200] + "...",
            'color': NODE_COLORS['paragraph'],
            'size': 25,
            'shape': 'ellipse'
        })
        
        edge_color = LEVEL_COLORS.get(doc['level'], '#95A5A6')
        edges.append({
            'from': prev_node,
            'to': p_id,
            'color': edge_color,
            'width': 3,
            'title': "Hop " + str(i+1)
        })
        prev_node = p_id
    
    # Answer node
    a_id = "A_" + str(doc['_id'])
    a_label = doc['answer'][:40] + '...' if len(doc['answer']) > 40 else doc['answer']
    
    nodes.append({
        'id': a_id,
        'label': a_label,
        'title': "Answer: " + doc['answer'],
        'color': NODE_COLORS['answer'],
        'size': 28,
        'shape': 'diamond'
    })
    
    edge_color = LEVEL_COLORS.get(doc['level'], '#95A5A6')
    edges.append({
        'from': prev_node,
        'to': a_id,
        'color': edge_color,
        'width': 3,
        'title': "Answer"
    })
    
    return nodes, edges

@app.route('/')
def index():
    # Get test cases for homepage
    test_cases = get_test_cases(20)
    return render_template_string(INDEX_HTML, test_cases=test_cases)

@app.route('/graph/<dataset>/<q_type>')
def graph(dataset, q_type):
    n = 250 if dataset == 'train' else 50
    data = get_sample_data(dataset, n, q_type)
    nodes, edges = build_graph_data(data)
    
    title = "HotpotQA - " + dataset.capitalize() + " Set (" + q_type.capitalize() + " Type)"
    
    nodes_json = json.dumps(nodes)
    edges_json = json.dumps(edges)
    
    html = GRAPH_TEMPLATE
    html = html.replace('TITLE_PLACEHOLDER', title)
    html = html.replace('NODES_PLACEHOLDER', nodes_json)
    html = html.replace('EDGES_PLACEHOLDER', edges_json)
    
    return html

@app.route('/test/<doc_id>')
def test_case(doc_id):
    """Show single test case with detailed info"""
    doc = db['validation'].find_one({'_id': doc_id})
    
    if not doc:
        return "Test case not found", 404
    
    nodes, edges = build_single_graph_data(doc)
    
    # Build full text info
    sf = doc.get('supporting_facts', {})
    titles = sf.get('title', []) if isinstance(sf, dict) else []
    
    context = doc.get('context', {})
    ctx_titles = context.get('title', []) if isinstance(context, dict) else []
    ctx_sentences = context.get('sentences', []) if isinstance(context, dict) else []
    
    paragraphs = []
    for i, title in enumerate(titles[:2]):
        full_text = ""
        for j, ct in enumerate(ctx_titles):
            if ct == title:
                if j < len(ctx_sentences):
                    sentences = ctx_sentences[j]
                    if isinstance(sentences, list):
                        full_text = " ".join(str(s) for s in sentences)
                    else:
                        full_text = str(sentences)
                break
        paragraphs.append({
            'title': str(title),
            'text': full_text
        })
    
    nodes_json = json.dumps(nodes)
    edges_json = json.dumps(edges)
    
    html = TEST_TEMPLATE
    html = html.replace('TITLE_PLACEHOLDER', "Test Case: " + doc_id[:20])
    html = html.replace('NODES_PLACEHOLDER', nodes_json)
    html = html.replace('EDGES_PLACEHOLDER', edges_json)
    html = html.replace('QUESTION_PLACEHOLDER', doc['question'])
    html = html.replace('ANSWER_PLACEHOLDER', doc['answer'])
    html = html.replace('TYPE_PLACEHOLDER', doc['type'])
    html = html.replace('LEVEL_PLACEHOLDER', doc['level'])
    html = html.replace('PARAGRAPHS_PLACEHOLDER', json.dumps(paragraphs))
    
    return html

INDEX_HTML = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>HotpotQA Multi-hop Path Visualization</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        h1 { color: #2c3e50; text-align: center; }
        .container { max-width: 1200px; margin: 0 auto; }
        .section { background: white; margin: 20px 0; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        h2 { color: #34495e; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
        .link-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-top: 15px; }
        .link-card { 
            background: #ecf0f1; 
            padding: 15px; 
            border-radius: 6px; 
            text-decoration: none; 
            color: #2c3e50;
            transition: transform 0.2s;
            border-left: 4px solid #3498db;
            display: block;
        }
        .link-card:hover { transform: translateX(5px); background: #d5dbdb; }
        .tag { 
            display: inline-block; 
            padding: 3px 8px; 
            border-radius: 3px; 
            font-size: 12px; 
            margin-top: 5px;
            margin-right: 5px;
        }
        .train { background: #3498db; color: white; }
        .val { background: #e67e22; color: white; }
        .bridge { background: #9b59b6; color: white; }
        .comparison { background: #1abc9c; color: white; }
        .test { background: #e74c3c; color: white; }
        .legend { 
            display: flex; 
            gap: 20px; 
            justify-content: center; 
            margin: 20px 0;
            flex-wrap: wrap;
        }
        .legend-item { display: flex; align-items: center; gap: 8px; }
        .color-box { width: 20px; height: 20px; border-radius: 3px; }
        .test-grid { 
            display: grid; 
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); 
            gap: 15px; 
            margin-top: 15px; 
        }
        .test-card { 
            background: #fff3f3; 
            padding: 15px; 
            border-radius: 6px; 
            text-decoration: none; 
            color: #2c3e50;
            transition: transform 0.2s;
            border-left: 4px solid #e74c3c;
            display: block;
        }
        .test-card:hover { transform: translateX(5px); background: #ffe6e6; }
        .test-question { 
            font-weight: bold; 
            margin-bottom: 8px;
            font-size: 14px;
        }
        .test-meta { 
            color: #7f8c8d; 
            font-size: 12px; 
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>HotpotQA Multi-hop Path Visualization</h1>
        
        <div class="legend">
            <div class="legend-item"><div class="color-box" style="background:#E74C3C"></div>Question</div>
            <div class="legend-item"><div class="color-box" style="background:#F39C12"></div>Paragraph</div>
            <div class="legend-item"><div class="color-box" style="background:#27AE60"></div>Answer</div>
            <div class="legend-item"><div class="color-box" style="background:#90EE90"></div>Easy</div>
            <div class="legend-item"><div class="color-box" style="background:#FFD700"></div>Medium</div>
            <div class="legend-item"><div class="color-box" style="background:#FF6B6B"></div>Hard</div>
        </div>

        <div class="section">
            <h2>Test Cases (20 Random Samples)</h2>
            <p style="color:#7f8c8d; font-size:14px;">Click to view individual multi-hop path visualization</p>
            <div class="test-grid">
                {% for case in test_cases %}
                <a href="/test/{{ case['_id'] }}" class="test-card">
                    <div class="test-question">{{ case['question'][:80] }}{% if case['question']|length > 80 %}...{% endif %}</div>
                    <div class="test-meta">
                        <span class="tag test">Test</span>
                        <span class="tag {{ case['type'] }}">{{ case['type'] }}</span>
                        <span class="tag" style="background:{% if case['level'] == 'easy' %}#90EE90{% elif case['level'] == 'medium' %}#FFD700{% else %}#FF6B6B{% endif %}; color: {% if case['level'] == 'medium' %}#333{% else %}white{% endif %};">{{ case['level'] }}</span>
                    </div>
                </a>
                {% endfor %}
            </div>
        </div>

        <div class="section">
            <h2>Training Set (500 samples)</h2>
            <div class="link-grid">
                <a href="/graph/train/bridge" class="link-card">
                    <strong>Bridge Type</strong> (250 samples)
                    <div>
                        <span class="tag train">Train</span>
                        <span class="tag bridge">Bridge</span>
                    </div>
                    <p style="margin-top:10px;color:#7f8c8d;font-size:14px;">
                        Multi-hop reasoning through intermediate entities
                    </p>
                </a>
                <a href="/graph/train/comparison" class="link-card">
                    <strong>Comparison Type</strong> (250 samples)
                    <div>
                        <span class="tag train">Train</span>
                        <span class="tag comparison">Comparison</span>
                    </div>
                    <p style="margin-top:10px;color:#7f8c8d;font-size:14px;">
                        Comparing multiple entities or facts
                    </p>
                </a>
            </div>
        </div>

        <div class="section">
            <h2>Validation Set (100 samples)</h2>
            <div class="link-grid">
                <a href="/graph/validation/bridge" class="link-card">
                    <strong>Bridge Type</strong> (50 samples)
                    <div>
                        <span class="tag val">Validation</span>
                        <span class="tag bridge">Bridge</span>
                    </div>
                </a>
                <a href="/graph/validation/comparison" class="link-card">
                    <strong>Comparison Type</strong> (50 samples)
                    <div>
                        <span class="tag val">Validation</span>
                        <span class="tag comparison">Comparison</span>
                    </div>
                </a>
            </div>
        </div>

        <div class="section" style="text-align:center; color:#7f8c8d; font-size:14px;">
            <p>Click on nodes to see details. Drag to rearrange. Scroll to zoom.</p>
            <p>Generated from HotpotQA distractor dataset</p>
        </div>
    </div>
</body>
</html>"""

GRAPH_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>TITLE_PLACEHOLDER</title>
    <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 0; }
        #header { 
            background: #2c3e50; 
            color: white; 
            padding: 15px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        #header h1 { margin: 0; font-size: 20px; }
        .back-btn { 
            background: #3498db; 
            color: white; 
            padding: 8px 16px; 
            text-decoration: none; 
            border-radius: 4px;
        }
        #mynetwork { 
            width: 100%; 
            height: calc(100vh - 60px); 
            background: #f8f9fa;
        }
        .legend { 
            position: fixed; 
            bottom: 20px; 
            left: 20px; 
            background: white; 
            padding: 15px; 
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.15);
            font-size: 12px;
        }
        .legend-item { display: flex; align-items: center; margin: 5px 0; gap: 8px; }
        .color-box { width: 15px; height: 15px; border-radius: 3px; }
    </style>
</head>
<body>
    <div id="header">
        <h1>TITLE_PLACEHOLDER</h1>
        <a href="/" class="back-btn">Back to Home</a>
    </div>
    <div id="mynetwork"></div>
    
    <div class="legend">
        <div class="legend-item"><div class="color-box" style="background:#E74C3C"></div>Question</div>
        <div class="legend-item"><div class="color-box" style="background:#F39C12"></div>Paragraph</div>
        <div class="legend-item"><div class="color-box" style="background:#27AE60"></div>Answer</div>
        <div class="legend-item"><div class="color-box" style="background:#90EE90"></div>Easy</div>
        <div class="legend-item"><div class="color-box" style="background:#FFD700"></div>Medium</div>
        <div class="legend-item"><div class="color-box" style="background:#FF6B6B"></div>Hard</div>
    </div>

    <script type="text/javascript">
        var nodes = new vis.DataSet(NODES_PLACEHOLDER);
        var edges = new vis.DataSet(EDGES_PLACEHOLDER);
        
        var container = document.getElementById('mynetwork');
        var data = { nodes: nodes, edges: edges };
        var options = {
            physics: {
                forceAtlas2Based: {
                    gravitationalConstant: -50,
                    centralGravity: 0.01,
                    springLength: 100,
                    springConstant: 0.08
                },
                maxVelocity: 50,
                solver: 'forceAtlas2Based',
                timestep: 0.35,
                stabilization: { iterations: 150 }
            },
            interaction: {
                hover: true,
                tooltipDelay: 200
            }
        };
        
        var network = new vis.Network(container, data, options);
    </script>
</body>
</html>"""

TEST_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>TITLE_PLACEHOLDER</title>
    <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 0; background: #f5f5f5; }
        #header { 
            background: #2c3e50; 
            color: white; 
            padding: 15px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        #header h1 { margin: 0; font-size: 20px; }
        .back-btn { 
            background: #3498db; 
            color: white; 
            padding: 8px 16px; 
            text-decoration: none; 
            border-radius: 4px;
        }
        .main-content {
            display: flex;
            height: calc(100vh - 60px);
        }
        #mynetwork { 
            width: 60%; 
            height: 100%; 
            background: #f8f9fa;
        }
        #info-panel { 
            width: 40%; 
            height: 100%; 
            padding: 20px;
            overflow-y: auto;
            background: white;
            box-shadow: -2px 0 8px rgba(0,0,0,0.1);
        }
        .info-section {
            margin-bottom: 20px;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 8px;
            border-left: 4px solid #3498db;
        }
        .info-section h3 {
            margin: 0 0 10px 0;
            color: #2c3e50;
            font-size: 16px;
        }
        .info-text {
            color: #34495e;
            line-height: 1.6;
            font-size: 14px;
        }
        .tag {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 12px;
            margin-right: 8px;
            margin-top: 5px;
        }
        .question-tag { background: #E74C3C; color: white; }
        .answer-tag { background: #27AE60; color: white; }
        .type-tag { background: #9b59b6; color: white; }
        .level-tag { background: #f39c12; color: white; }
        .paragraph-box {
            background: #fff3e0;
            padding: 12px;
            margin: 10px 0;
            border-radius: 6px;
            border-left: 3px solid #F39C12;
        }
        .paragraph-title {
            font-weight: bold;
            color: #e65100;
            margin-bottom: 5px;
        }
        .paragraph-text {
            color: #5d4037;
            font-size: 13px;
            line-height: 1.5;
        }
        .legend { 
            position: fixed; 
            bottom: 20px; 
            left: 20px; 
            background: white; 
            padding: 10px; 
            border-radius: 6px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.15);
            font-size: 11px;
        }
        .legend-item { display: flex; align-items: center; margin: 3px 0; gap: 6px; }
        .color-box { width: 12px; height: 12px; border-radius: 2px; }
    </style>
</head>
<body>
    <div id="header">
        <h1>TITLE_PLACEHOLDER</h1>
        <a href="/" class="back-btn">Back to Home</a>
    </div>
    <div class="main-content">
        <div id="mynetwork"></div>
        <div id="info-panel">
            <div class="info-section">
                <h3>Question</h3>
                <div class="info-text">QUESTION_PLACEHOLDER</div>
                <div>
                    <span class="tag type-tag">TYPE_PLACEHOLDER</span>
                    <span class="tag level-tag">LEVEL_PLACEHOLDER</span>
                </div>
            </div>
            
            <div class="info-section">
                <h3>Answer</h3>
                <div class="info-text">ANSWER_PLACEHOLDER</div>
            </div>
            
            <div class="info-section">
                <h3>Supporting Paragraphs</h3>
                <div id="paragraphs-container"></div>
            </div>
        </div>
    </div>
    
    <div class="legend">
        <div class="legend-item"><div class="color-box" style="background:#E74C3C"></div>Question</div>
        <div class="legend-item"><div class="color-box" style="background:#F39C12"></div>Paragraph</div>
        <div class="legend-item"><div class="color-box" style="background:#27AE60"></div>Answer</div>
    </div>

    <script type="text/javascript">
        var nodes = new vis.DataSet(NODES_PLACEHOLDER);
        var edges = new vis.DataSet(EDGES_PLACEHOLDER);
        
        var container = document.getElementById('mynetwork');
        var data = { nodes: nodes, edges: edges };
        var options = {
            physics: {
                forceAtlas2Based: {
                    gravitationalConstant: -50,
                    centralGravity: 0.01,
                    springLength: 100,
                    springConstant: 0.08
                },
                maxVelocity: 50,
                solver: 'forceAtlas2Based',
                timestep: 0.35,
                stabilization: { iterations: 150 }
            },
            interaction: {
                hover: true,
                tooltipDelay: 200
            }
        };
        
        var network = new vis.Network(container, data, options);
        
        // Render paragraphs
        var paragraphs = PARAGRAPHS_PLACEHOLDER;
        var container = document.getElementById('paragraphs-container');
        paragraphs.forEach(function(p, idx) {
            var div = document.createElement('div');
            div.className = 'paragraph-box';
            div.innerHTML = '<div class="paragraph-title">Paragraph ' + (idx+1) + ': ' + p.title + '</div>' +
                           '<div class="paragraph-text">' + p.text + '</div>';
            container.appendChild(div);
        });
    </script>
</body>
</html>"""

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)