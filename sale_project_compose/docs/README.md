# sale_project_compose - routine: repo file and template in the same commit

## The soft coupling (design D5)

The task packages live in Odoo as projects marked `is_template = True`. The
module list lives in the Salt repo file (`odoo/repos/packages/*.repo`). There
is **no `#template:` line** in the `.repo` file and **no automatic check** that
the two stay in step.

## The routine

When a package changes - a module is added, removed or renamed - do both in the
same commit:

1. Edit the repo file (`modules:` line).
2. Edit the matching template project in Odoo (add/remove/rename the step, set
   `sequence`).
3. Commit the repo-file change with a message that names the template project.

## What is not checked

Nothing verifies that the template still matches the package. A future
`repo_pkg_verify`-style check could compare the template name against the
package name, but that is outside this change. Until then the routine is the
only thing holding them together, and a drifted template produces a project
with the wrong onboarding steps, silently.

## Naming convention

A template is named after the package it mirrors, with the `(TEMPLATE)` suffix
that `project_template` adds automatically:

```
package:  workspace.repo
template: Odoo drift - workspace (TEMPLATE)
```

The suffix is what `project_template` uses to strip the marker when a project
is created from the template.
