"""
R1 Milestone: FastAPI OpenAPI Route & Contract Introspection Tool.
Extracts all registered endpoints, HTTP methods, paths, parameters,
request bodies, response models, security schemes, and WebSocket routes.
"""

import sys
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import app

openapi_schema = app.openapi()

inventory = {
    "title": openapi_schema.get("info", {}).get("title"),
    "version": openapi_schema.get("info", {}).get("version"),
    "total_paths": len(openapi_schema.get("paths", {})),
    "endpoints": [],
    "websocket_routes": [],
    "components": list(openapi_schema.get("components", {}).get("schemas", {}).keys()),
}

for path, path_item in openapi_schema.get("paths", {}).items():
    for method, operation in path_item.items():
        if method.lower() not in ("get", "post", "put", "delete", "patch"):
            continue
        
        # Check security requirements
        security = operation.get("security", [])
        auth_required = "None"
        if security:
            auth_required = "Bearer / Token"
            
        endpoint_info = {
            "method": method.upper(),
            "path": path,
            "summary": operation.get("summary", ""),
            "description": operation.get("description", ""),
            "tags": operation.get("tags", []),
            "operation_id": operation.get("operationId", ""),
            "auth_required": auth_required,
            "parameters": [
                {
                    "name": p.get("name"),
                    "in": p.get("in"),
                    "required": p.get("required", False),
                    "schema": p.get("schema", {}),
                }
                for p in operation.get("parameters", [])
            ],
            "request_body": operation.get("requestBody", {}),
            "responses": {
                code: {
                    "description": resp.get("description", ""),
                    "content_types": list(resp.get("content", {}).keys()),
                }
                for code, resp in operation.get("responses", {}).items()
            },
        }
        inventory["endpoints"].append(endpoint_info)

# Inspect WebSocket routes from app.routes
for route in app.routes:
    if "WebSocketEndpoint" in route.__class__.__name__ or "websocket" in getattr(route, "path", "").lower():
        inventory["websocket_routes"].append({
            "path": route.path,
            "name": getattr(route, "name", "websocket"),
            "endpoint": str(getattr(route, "endpoint", "")),
        })

output_file = PROJECT_ROOT / "data" / "api_inventory.json"
with open(output_file, "w", encoding="utf-8") as f:
    json.dump(inventory, f, indent=2)

print(f"Exported {len(inventory['endpoints'])} REST endpoints and {len(inventory['websocket_routes'])} WebSocket routes to {output_file}")
print(f"Total Component Schemas: {len(inventory['components'])}")
