# Provider examples

[Start with the Keep a Changelog template](CHANGELOG.md) for a generated provider. Replace the example entries and comparison links.

[Download the five example addons](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/GazetteExamples.zip) · [Choose an integration](../docs/PROVIDER_TEMPLATE.md)

Each folder contains a standalone provider. To integrate one, copy its
`GazetteProvider.lua` into your addon and list it in your existing TOC.
The ZIP uses prefixed folder names to keep installed examples separate.

Edit only the data above the adapter marker. To change the shared adapter,
edit Basic, run `python3 tools/build.py --sync` at the repository root,
then run the tests. The build includes the [MIT notice](../LICENSE) in each
file so the provider can travel with your project.
