# Conftest policies for workloads. Conftest runs every "deny" rule against
# each YAML document; any message produced = the check fails.
package main

import rego.v1

workload_kinds := {"Deployment", "StatefulSet", "DaemonSet"}

# every container in the workload's Pod template
containers contains c if {
	input.kind in workload_kinds
	some c in input.spec.template.spec.containers
}

name := sprintf("%s/%s", [input.kind, input.metadata.name])

deny contains msg if {
	some c in containers
	not c.resources.limits.cpu
	msg := sprintf("%s: container %q has no cpu limit", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.resources.limits.memory
	msg := sprintf("%s: container %q has no memory limit", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.resources.requests.cpu
	msg := sprintf("%s: container %q has no cpu request", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.resources.requests.memory
	msg := sprintf("%s: container %q has no memory request", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.livenessProbe
	msg := sprintf("%s: container %q has no liveness probe", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.readinessProbe
	msg := sprintf("%s: container %q has no readiness probe", [name, c.name])
}

# image must have a pinned tag that is not "latest"
deny contains msg if {
	some c in containers
	not pinned(c.image)
	msg := sprintf("%s: container %q uses an unpinned image %q", [name, c.name, c.image])
}

pinned(image) if {
	regex.match(`:[^/:]+$`, image) # has a tag after the last slash
	not endswith(image, ":latest")
}

# must not run as root (set on the container or on the whole Pod)
deny contains msg if {
	some c in containers
	not runs_as_non_root(c)
	msg := sprintf("%s: container %q may run as root (set runAsNonRoot: true)", [name, c.name])
}

runs_as_non_root(c) if c.securityContext.runAsNonRoot == true

runs_as_non_root(_) if input.spec.template.spec.securityContext.runAsNonRoot == true
