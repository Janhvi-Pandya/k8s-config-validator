# Unit tests for the policies. Run with: conftest verify --policy policy
package main

import rego.v1

good := {
	"kind": "Deployment",
	"metadata": {"name": "good"},
	"spec": {"template": {"spec": {"containers": [{
		"name": "web",
		"image": "sample-app:0.2.0",
		"resources": {
			"requests": {"cpu": "50m", "memory": "64Mi"},
			"limits": {"cpu": "200m", "memory": "128Mi"},
		},
		"livenessProbe": {"httpGet": {"path": "/healthz", "port": 5000}},
		"readinessProbe": {"httpGet": {"path": "/ready", "port": 5000}},
		"securityContext": {"runAsNonRoot": true},
	}]}}},
}

bad := {
	"kind": "Deployment",
	"metadata": {"name": "bad"},
	"spec": {"template": {"spec": {"containers": [{"name": "web", "image": "sample-app:latest"}]}}},
}

test_good_deployment_passes if {
	count(deny) == 0 with input as good
}

test_bad_deployment_gets_every_message if {
	# 4 resource fields + 2 probes + latest tag + root = 8
	count(deny) == 8 with input as bad
}

test_missing_memory_limit_is_flagged if {
	some msg in deny with input as bad
	contains(msg, "no memory limit")
}

test_untagged_image_is_unpinned if {
	untagged := json.patch(good, [{"op": "replace", "path": "/spec/template/spec/containers/0/image", "value": "sample-app"}])
	some msg in deny with input as untagged
	contains(msg, "unpinned image")
}

test_service_is_ignored if {
	count(deny) == 0 with input as {"kind": "Service", "metadata": {"name": "svc"}, "spec": {}}
}
