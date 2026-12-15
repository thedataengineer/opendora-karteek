# OpenDORA Plugin for Backstage

Welcome to the OpenDORA plugin!

This plugin allows you to see DORA metrics for the teams within Backstage.

## Setup

1. Install this plugin:

```bash
# From your Backstage root directory
yarn --cwd packages/app add @devoteam-nl/open-dora-backstage-plugin
```

2. Make sure the [OpenDORA backend](https://github.com/DevoteamNL/opendora/blob/main/devlake-go/DEPLOYMENT.md) is deployed.

3. Configure the url from which the OpenDORA API is accessible.

```yaml
# app-config.yaml
open-dora:
  apiBaseUrl: http://localhost:10666
```

### Entity Pages

1. Add a route to the plugin page:

```jsx
// In packages/app/src/App.tsx
import { OpenDoraPluginPage } from '@devoteam-nl/open-dora-backstage-plugin';

...
const routes = (
  <FlatRoutes>
    {/* other routes... */}
    <Route path="/open-dora" element={<OpenDoraPluginPage />} />
  </FlatRoutes>
);
```

2. Add the plugin as a tab to your side-navigation:

```jsx
// In packages/app/src/components/Root/Root.tsx
export const Root = ({ children }: PropsWithChildren<{}>) => (
  <SidebarPage>
    <Sidebar>
      {/* other sidebar groups... */}
      <SidebarGroup label="Menu" icon={<MenuIcon />}>
        {/* other sidebar items... */}
        <SidebarItem icon={ExtensionIcon} to="open-dora" text="OpenDORA" />
      </SidebarGroup>

      {/* other sidebar groups... */}
    </Sidebar>
    {children}
  </SidebarPage>
);
```

### Semantic Engineering

The optional panel shows sprint productivity, rework and evidence for
OWASP, MITRE ATLAS and AI-DLC. Sprint selection is independent of the DORA
chart aggregation. No report request is made until configured.

1. From the OpenDORA repository root, generate one JSON file per project into
   a new or empty directory. The example produces synthetic `demo.json`.
   Omit the example path to use recorded snapshots. The semantic CI workflow
   also produces an artifact when sprint data exists.

   ```sh
   python3 semantic/spec_sprint.py --backstage-dir /tmp/opendora-reports semantic/spec_sprint.example.json
   ```

2. Serve the generated files through an authorized endpoint. Only publish
   approved reports from trusted builds. Enforce read access on the server
   for each project. The browser's project and entity checks prevent display
   mistakes, and do not implement access control. The plugin uses Backstage's
   Fetch API. Never expose raw sprint snapshots or credentials in app config.

   ```yaml
   open-dora:
     apiBaseUrl: http://localhost:10666
     semanticReportsUrl: https://reports.example.org/opendora
     semanticProject: demo
   ```

3. The standalone page uses `semanticProject`. For the catalog page, import
   `EntityDashboardComponent` from the plugin and add it within the entity layout.

   ```jsx
   <EntityLayout.Route path="/open-dora" title="OpenDORA">
     <EntityDashboardComponent />
   </EntityLayout.Route>
   ```

   The catalog entity name selects the report filename by default.
   Set `metadata.annotations["opendora.io/semantic-project"]` to override the
   project without changing DevLake queries. Every sprint on a catalog page
   must have the matching lowercase `entity_ref`, such as `component:default/demo`.
   An entity mismatch leaves the DORA charts available and shows a report error.

The [snapshot guide](../../../semantic/sprints/README.md) explains scoring.
The [ECL catalog](../../../semantic/SKG.md) describes the source paths in the
failed checks panel. These pointers identify records for authorized reviewers.
The report omits reviewer names, raw evidence references and request IDs.

The panel also shows these sections when the report contains them. Older
reports still render.

| Section                             | Source                                                                                          |
| ----------------------------------- | ----------------------------------------------------------------------------------------------- |
| Production follow-up                | [Release mapping](../../../semantic/sprints/README.md#follow-accepted-requests-into-production) |
| Lifecycle phases and review actions | [Review guidance](../../../semantic/sprints/README.md#work-through-a-review)                    |
| Cohort comparison                   | [Comparison file](../../../semantic/sprints/README.md#compare-two-cohorts)                      |

### Business impact explorer

Use the [delivery publisher](../../../semantic/SKG.md#trace-a-delivery) to
include component-wide delivery paths in the same project report.
The panel appears automatically when the report contains delivery data.
Select a change, then a node to inspect its incoming relationship, source,
confidence and observation time. The first node selects the first relationship.
The explorer shows the ECL owner, version and freshness independently of
the sprint selector. An invalid path or mismatched component rejects the report.

Set the catalog annotation `github.com/project-slug` to the full owner/repository
value stored in DevLake to scope both charts and benchmarks. Without that
annotation, requests retain the component name as the project filter.
