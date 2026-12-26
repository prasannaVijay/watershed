"""Generate a portable review copy of the same locally served map."""
from pathlib import Path
import base64
import gzip

def export_preview(root, output, *, compressed=False):
    root = Path(root)
    web = root / "web"
    html = (web / "index.html").read_text()
    css = (web / "style.css").read_text()
    js = (web / "app.js").read_text()
    prefix = "Promise.all([fetch('../data/processed/graph.json').then(r=>{if(!r.ok)throw Error('Build the graph first');return r.json()}),fetch('world.geojson').then(r=>r.json())])"
    replacement = "Promise.resolve([JSON.parse(document.getElementById('embedded-graph').textContent),JSON.parse(document.getElementById('embedded-map').textContent)])"
    if compressed:
        # Embed the exact processed graph and geometry, compressed for static hosting.
        # Native browser decompression avoids third-party libraries and external requests.
        replacement = (
            "(async()=>{"
            "const decode=async id=>{"
            "if(typeof DecompressionStream==='undefined')throw Error('A modern browser with gzip decompression support is required');"
            "const bytes=Uint8Array.from(atob(document.getElementById(id).textContent.trim()),c=>c.charCodeAt(0));"
            "return JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text());"
            "};return Promise.all([decode('embedded-graph'),decode('embedded-map')])})()"
        )
    if prefix not in js:
        raise ValueError("App loading code has changed; update preview exporter")
    js = js.replace(prefix, replacement, 1)
    graph = (root / "data/processed/graph.json").read_text().replace("</", "<\\/")
    geometry = (web / "world.geojson").read_text().replace("</", "<\\/")
    data_type = "application/json"
    if compressed:
        def encode(path):
            return base64.b64encode(gzip.compress(path.read_bytes(), mtime=0)).decode("ascii")
        graph = encode(root / "data/processed/graph.json")
        geometry = encode(web / "world.geojson")
        data_type = "application/gzip"
    html = html.replace('<link rel="stylesheet" href="style.css">', "<style>"+css+"</style>")
    html = html.replace('<script src="app.js"></script>',
        '<script type="'+data_type+'" id="embedded-graph">'+graph+'</script>\n'
        '<script type="'+data_type+'" id="embedded-map">'+geometry+'</script>\n'
        '<script>'+js+'</script>')
    output = Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(html)
    return output
