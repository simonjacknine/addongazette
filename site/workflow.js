// Only the opt-in sequence ledger needs write access. Validate paths before emitting YAML.
const GazetteWorkflow = (() => {
    const fixedRef=/^(?:v[1-9]\d*\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-hotfix)?|[0-9a-f]{40})$/;
    function validRef(ref) {
        return typeof ref==="string" && (ref==="stable" || /^v[1-9]\d*$/.test(ref) || fixedRef.test(ref));
    }
    function defaultRef(migrated) {
        // Preserve the requested tag or full commit for migrations run through the Action.
        const ref = migrated && typeof module!=="undefined" && process.env.GAZETTE_ACTION_REF;
        return validRef(ref) ? ref : "stable";
    }
    // Keep staging paths relative to the checkout. Only the ZIP filename may be a glob.
    function jobFilename(path) {
        if (typeof path!=="string") return "";
        const parts=path.replace(/^\.\//,"").split("/");
        const file=parts.pop();
        return parts.every(part=>part!=="." && part!==".." && /^[\w.!-]+$/.test(part)) ? file : "";
    }
    const packagerAction="BigWigsMods/packager@01e8631a69c69d7654c788d152630d5fed9e3812 # v2.7.0";
    function render({addon,source,changelog="",locale,projectId="",tagSuffix="",formatCheck="off",migrated=false,translations={},aliases={},
                    stagedToc="",archivePath="",
                    packager="standalone",actionRef=defaultRef(migrated),optionalDependency=true,idStrategy="numeric",initState=false}, existingJob) {
        const bigwigs=packager==="bigwigs";
        const sequence=idStrategy==="sequence";
        const checkedIn=source==="provider";
        if (!["standalone","bigwigs"].includes(packager)) throw Error("Unknown packager.");
        if (!["numeric","sequence"].includes(idStrategy) || typeof initState!=="boolean" ||
            typeof optionalDependency!=="boolean" || (initState && !sequence) || (sequence && !bigwigs))
            throw Error("Invalid workflow options.");
        if (bigwigs && (tagSuffix || migrated))
            throw Error("Keep the full BigWigs version. Use the migration guide for existing IDs.");
        if (!validRef(actionRef)) throw Error("Choose a Gazette Action release tag or a full commit SHA.");
        const action="simonjacknine/addongazette@" + actionRef;
        if (!/^!*[A-Za-z0-9_][A-Za-z0-9_-]*$/.test(addon) || addon.length>128)
            throw Error("Enter a folder name such as QuestAtlas.");
        if (!/^[a-z]{2}[A-Z]{2}$/.test(locale))
            throw Error("Use a content language such as enUS.");
        if (!["changelog","github","tag"].includes(source) && !(bigwigs && (source==="bigwigs" || checkedIn)))
            throw Error("Unknown release source.");
        if (checkedIn && (sequence || Object.keys(translations).length || Object.keys(aliases).length))
            throw Error("A checked-in provider manages its own IDs and translations.");
        const prebuild=source==="bigwigs" && changelog==="";
        if ((source==="changelog" || source==="bigwigs") && !prebuild && !/^(?:[\w-]+\/)*[\w-][\w.-]*\.md$/i.test(changelog))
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
        if (sequence) {
            extra.push("          id-strategy: sequence","          state-branch: 'gazette-state/"+addon+"'");
            if (initState) extra.push("          init-state: 'true' # Remove after the first ledger write, even if packaging fails.");
        }
        mappings("translations",translations,(_,path)=>/^(?:[\w-]+\/)*[\w-][\w.-]*\.md$/i.test(path));
        for (const language of Object.keys(translations)) languages.add(language);
        mappings("locale-aliases",aliases,(_,target)=>languages.has(target));
        if (projectId && !/^[1-9][0-9]{0,9}$/.test(projectId))
            throw Error("Use the numeric CurseForge project ID of your addon.");
        if (existingJob) {
            // These sources or ID strategies need extra workflow configuration.
            if (migrated || sequence || tagSuffix || (!checkedIn && source!=="changelog")) return null;
            if (!bigwigs && stagedToc!=="" && jobFilename(stagedToc)!==addon+".toc")
                throw Error("Use a relative path ending in "+addon+".toc.");
            if (archivePath!=="") {
                const file=jobFilename(archivePath);
                if (!/^[\w!*-][\w.!*-]*\.zip$/i.test(file) || (!bigwigs && file.includes("*")))
                    throw Error(bigwigs ? "Use a relative ZIP path or pattern such as .release/*.zip."
                        : "Use the relative path to one ZIP, such as dist/"+addon+".zip.");
            }
        }
        const tags=!bigwigs ? "['v*']" : sequence || checkedIn ? "['*']" : "['v[0-9]+.[0-9]+.[0-9]+', '[0-9]+.[0-9]+.[0-9]+']";
        const trigger=source==="github" ? "  release:\n    types: [published]" : "  push:\n    tags: "+tags;
        const input={
            changelog:"\n          changelog: '"+changelog+"'",
            bigwigs:"\n          changelog: '"+(prebuild ? ".release/"+addon+"/CHANGELOG.md" : changelog)+"'",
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
        const stage=existingJob ? "dist/" : "${{ runner.temp }}/gazette-build/";
        const toc=existingJob && stagedToc ? stagedToc : stage+addon+"/"+addon+".toc";
        const archive=existingJob && archivePath ? archivePath : bigwigs ? ".release/*.zip" : stage+addon+".zip";
        const location=bigwigs ? `packager: bigwigs
          addon-name: '${addon}'
          optional-dependency: '${optionalDependency}'` : "toc: '"+toc+"'";
        const before=checkedIn ? `
      - name: Validate the checked-in provider
        uses: ${action}
        with:
          mode: validate
          ${location}
          locale: ${locale}` : `
      - name: Generate and validate patch notes
        uses: ${action}
        with:
          mode: generate
          source: ${source}${input}
          ${location}
          content-locale: ${locale}${extra.length ? "\n"+extra.join("\n") : ""}`;
        const after=`
      - name: Verify the provider and TOC in the ZIP${existingJob ? "\n        id: gazette_check" : ""}
        uses: ${action}
        with:
          mode: verify-zip${projectId ? "\n          directory-registration: 'true'\n          curseforge-project-id: '"+projectId+"'" : ""}
          ${location}${bigwigs ? "\n          locale: "+locale : ""}
          archive: '${archive}'`;
        if (existingJob) {
            const unindent=step => step.slice(1).replace(/^      /gm,"");
            return {before:unindent(before), after:unindent(after)};
        }
        return `name: Build ${addon} with Addon Gazette
on:
${trigger}
permissions:
  contents: ${sequence ? `write
concurrency:
  group: gazette-${addon}
  cancel-in-progress: false` : "read"}
jobs:
  package:
    runs-on: ubuntu-latest
    timeout-minutes: 10${bigwigs ? "" : `
    env:
      ADDON: '${addon}'`}
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6
        with:
          persist-credentials: ${sequence}${bigwigs || source==="tag" ? "\n          fetch-depth: 0" : ""}
      - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1 # v6
        with:
          python-version: '3.12'${checkedIn ? before : `
      - uses: actions/setup-node@249970729cb0ef3589644e2896645e5dc5ba9c38 # v6
        with:
          node-version: '24'${prebuild ? `
      - name: Collect the BigWigs changelog without creating or uploading ZIPs
        uses: ${packagerAction}
        with:
          args: -d -z` : ""}${bigwigs ? "" : `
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
          PY`}${before}${migrated ? `
      - name: Require the reviewed ledger and provider for this release
        run: |
          git diff --exit-code -- ".gazette/$ADDON.json"
          cmp "./$ADDON/GazetteProvider.lua" "$RUNNER_TEMP/gazette-build/$ADDON/GazetteProvider.lua"` : ""}`}
      - name: ${bigwigs ? `Build with BigWigs without publishing
        uses: ${packagerAction}
        with:
          args: -d` : `Package the staged folder
        working-directory: '${stage}'
        run: zip -qr "$ADDON.zip" "$ADDON"`}${after}${notes}
      - uses: actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f # v6
        with:
          name: '${addon}-package'
          path: '${archive}'${bigwigs ? "\n          include-hidden-files: true" : ""}
          if-no-files-found: error
          compression-level: 0
`;
    }
    return {
        build:options=>render(options,false),
        steps:options=>render(options,true),
        isFixedRef:ref=>fixedRef.test(ref)
    };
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
