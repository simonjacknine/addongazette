// Download a read-only GitHub workflow. Only validated path components enter YAML.
const GazetteWorkflow = (() => {
    const action = "simonjacknine/addongazette@f592def4ff6ef4ae81dc661616c2d2fd21907d62";
    function build({addon,source,changelog,locale}) {
        if (!/^!*[A-Za-z0-9_][A-Za-z0-9_-]*$/.test(addon) || addon.length>128)
            throw Error("Enter a folder name such as QuestAtlas.");
        if (!/^[a-z]{2}[A-Z]{2}$/.test(locale))
            throw Error("Use a content language such as enUS.");
        if (!["changelog","github","tag"].includes(source)) throw Error("Unknown release source.");
        if (source==="changelog" && !/^(?:[\w-]+\/)*[\w-][\w.-]*\.md$/i.test(changelog))
            throw Error("Use a relative Markdown path such as docs/CHANGELOG.md.");
        const trigger=source==="github" ? "  release:\n    types: [published]" : "  push:\n    tags: ['v*']";
        const input={
            changelog:"\n          changelog: '"+changelog+"'",
            github:"\n          tag: ${{ github.event.release.tag_name }}\n          release-file: ${{ github.event_path }}",
            tag:""
        }[source];
        const stage="${{ runner.temp }}/gazette-build/";
        const toc=stage+addon+"/"+addon+".toc";
        return `name: Build ${addon} with Addon Gazette
on:
${trigger}
permissions:
  contents: read
jobs:
  package:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    env:
      ADDON: '${addon}'
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6
        with:
          persist-credentials: false${source==="tag" ? "\n          fetch-depth: 0" : ""}
      - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1 # v6
        with:
          python-version: '3.12'
      - uses: actions/setup-node@249970729cb0ef3589644e2896645e5dc5ba9c38 # v6
        with:
          node-version: '24'
      - name: Stage the addon and expand the optional TOC version token
        run: |
          mkdir "$RUNNER_TEMP/gazette-build"
          cp -R "./$ADDON" "$RUNNER_TEMP/gazette-build/"
          cd "$RUNNER_TEMP/gazette-build/$ADDON"
          python3 - <<'PY'
          import os, pathlib, re
          tag = os.environ["GITHUB_REF_NAME"]
          if not re.fullmatch(r"v?[0-9]+[.][0-9]+[.][0-9]+", tag):
              raise SystemExit("Expected an X.Y.Z release tag")
          toc = pathlib.Path(os.environ["ADDON"] + ".toc")
          toc.write_bytes(toc.read_bytes().replace(b"@project-version@", tag.removeprefix("v").encode()))
          PY
      - name: Generate and validate patch notes
        uses: ${action}
        with:
          mode: generate
          source: ${source}${input}
          toc: '${toc}'
          content-locale: ${locale}
      - name: Package the staged folder
        working-directory: '${stage}'
        run: zip -qr "$ADDON.zip" "$ADDON"
      - name: Verify the provider and TOC in the ZIP
        uses: ${action}
        with:
          mode: verify-zip
          toc: '${toc}'
          archive: '${stage}${addon}.zip'
      - uses: actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f # v6
        with:
          name: '${addon}-package'
          path: '${stage}${addon}.zip'
          if-no-files-found: error
          compression-level: 0
`;
    }
    return {build};
})();
if (typeof module!=="undefined") module.exports=GazetteWorkflow;
