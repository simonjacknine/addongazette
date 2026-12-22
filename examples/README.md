# Provider examples

The [structured example](Structured/GazetteProvider.lua) shows all six change types from
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). To generate a provider
from Markdown, [copy the template](CHANGELOG.md) and replace the example entries and comparison links.

[Download the five example addons](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/GazetteExamples.zip) · [Choose an integration](../docs/PROVIDER_TEMPLATE.md)

Each folder contains a standalone provider. To integrate one, copy its
`GazetteProvider.lua` into your addon and list it in your existing TOC.
The ZIP uses prefixed folder names to keep installed examples separate.
Install it in the [same client as Gazette](../README.md#install). The five
examples target all five clients. Keep your addon's own Interface values.

Edit only the data above the adapter marker. To change the shared adapter,
edit Basic, run `python3 tools/build.py --sync` at the repository root,
then run the tests. The build includes the [MIT notice](../LICENSE) in each
file so the provider can travel with your project.
