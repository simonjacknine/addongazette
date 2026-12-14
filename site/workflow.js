// Download a read-only GitHub workflow. Only validated path components enter YAML.
const GazetteWorkflow = (() => {
    // A migration run via a pinned Action can reuse the caller's exact revision.
    const ref = typeof module !== "undefined" && process.env.GAZETTE_ACTION_REF;
    const revision = /^[0-9a-f]{40}$/.test(ref) ? ref : "66d47ca7fdfa7018fd8f6d12f82c2a7e8090f971";
    const action = "simonjacknine/addongazette@" + revision;
    function build({addon,source,changelog,locale,projectId="",tagSuffix="",formatCheck="off",migrated=false,translations={},aliases={}}) {
        if (!/^!*[A-Za-z0-9_][A-Za-z0-9_-]*$/.test(addon) || addon.length>128)
            throw Error("Enter a folder name such as QuestAtlas.");
        if (!/^[a-z]{2}[A-Z]{2}$/.test(locale))
            throw Error("Use a content language such as enUS.");
        if (!["changelog","github","tag"].includes(source)) throw Error("Unknown release source.");
        if (source==="changelog" && !/^(?:[\w-]+\/)*[\w-][\w.-]*\.md$/i.test(changelog))
            throw Error("Use a relative Markdown path such as docs/CHANGELOG.md.");
        if (tagSuffix && !/^[-+][A-Za-z0-9][A-Za-z0-9.-]{0,62}$/.test(tagSuffix))
            throw Error("Use a literal suffix such as -hotfix.");
        const languages=new Set([locale]);
        const extra=[];
        if (!["off","warn","strict"].includes(formatCheck) || (source!=="changelog" && formatCheck!=="off"))
            throw Error("Choose off, warn or strict for a changelog format check.");
        if (formatCheck!=="off") extra.push("          format-check: "+formatCheck);
        function mappings(field, data, check) {
            const keys=Object.keys(data).sort();
            if (keys.length) extra.push("          "+field+": |");
            for (const key of keys) {
                if (!/^[a-z]{2}[A-Z]{2}$/.test(key) || languages.has(key) || !check(key,data[key]))
                    throw Error("Invalid "+field+" entry.");
                extra.push("            "+key+"="+data[key]);
            }
        }
        if (tagSuffix) extra.push("          tag-suffix: '"+tagSuffix+"'");
        if (migrated) extra.push("          id-strategy: sequence","          state: '.gazette/"+addon+".json'");
        mappings("translations",translations,(_,path)=>/^(?:[\w-]+\/)*[\w-][\w.-]*\.md$/i.test(path));
        for (const language of Object.keys(translations)) languages.add(language);
        mappings("locale-aliases",aliases,(_,target)=>languages.has(target));
        if (projectId && !/^[1-9][0-9]{0,9}$/.test(projectId))
            throw Error("Use the numeric CurseForge project ID of your addon.");
        const trigger=source==="github" ? "  release:\n    types: [published]" : "  push:\n    tags: ['v*']";
        const input={
            changelog:"\n          changelog: '"+changelog+"'",
            github:"\n          tag: ${{ github.event.release.tag_name }}\n          release-file: ${{ github.event_path }}",
            tag:""
        }[source];
        const notes=source==="changelog" ? `
      - name: Prepare release notes for GitHub
        id: notes
        uses: ${action}
        with:
          mode: release-notes
          changelog: '${changelog}'${tagSuffix ? "\n          tag-suffix: '"+tagSuffix+"'" : ""}
      - uses: actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f # v6
        with:
          name: '${addon}-release-notes'
          path: ${"${{ steps.notes.outputs.release-notes-path }}"}
          if-no-files-found: error` : "";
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
          tag = os.environ["GITHUB_REF_NAME"]${tagSuffix ? '.removesuffix("'+tagSuffix+'")' : ""}
          if not re.fullmatch(r"${migrated ? 'v[0-9][A-Za-z0-9.+_-]*' : 'v?[0-9]+[.][0-9]+[.][0-9]+'}", tag):
              raise SystemExit("Invalid release tag")
          toc = pathlib.Path(os.environ["ADDON"] + ".toc")
          toc.write_bytes(toc.read_bytes().replace(b"@project-version@", tag.removeprefix("v").encode()))
          PY
      - name: Generate and validate patch notes
        uses: ${action}
        with:
          mode: generate
          source: ${source}${input}
          toc: '${toc}'
          content-locale: ${locale}${extra.length ? "\n"+extra.join("\n") : ""}${migrated ? `
      - name: Require the reviewed ledger and provider for this release
        run: |
          git diff --exit-code -- ".gazette/$ADDON.json"
          cmp "./$ADDON/GazetteProvider.lua" "$RUNNER_TEMP/gazette-build/$ADDON/GazetteProvider.lua"` : ""}
      - name: Package the staged folder
        working-directory: '${stage}'
        run: zip -qr "$ADDON.zip" "$ADDON"
      - name: Verify the provider and TOC in the ZIP
        uses: ${action}
        with:
          mode: verify-zip${projectId ? "\n          directory-registration: 'true'\n          curseforge-project-id: '"+projectId+"'" : ""}
          toc: '${toc}'
          archive: '${stage}${addon}.zip'${notes}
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
if (typeof module!=="undefined") {
    module.exports=GazetteWorkflow;
    if (require.main===module) {
        try {
            const options=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
            process.stdout.write(GazetteWorkflow.build(options));
        } catch (e) {
            process.stderr.write(e.message+"\n");
            process.exitCode=1;
        }
    }
}
