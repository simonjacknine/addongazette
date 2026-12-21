"use strict";

const GazetteAutomation = ({el, download, copy, feedback}) => {
    const buttons = el("workflow").querySelectorAll("[data-packager]");
    const packagerSelect = el("workflowPackager");
    let previousPlan, bigwigsSource;
    const sourceSelect = el("workflowSource");

    function selectPackager(name) {
        packagerSelect.value = name;
        const hash = name === "bigwigs" ? "#bigwigs" : "#workflow";
        for (const link of document.querySelectorAll("#buildStep, [data-automate]")) link.href = hash;
        for (const button of buttons) {
            button.setAttribute("aria-pressed", String(button.dataset.packager === name));
        }
        const bigwigs = name === "bigwigs";
        for (const id of ["bigwigsLog", "bigwigsProvider"]) el(id).hidden = el(id).disabled = !bigwigs;
        if (sourceSelect.selectedOptions[0].disabled) {
            bigwigsSource = sourceSelect.value;
            sourceSelect.value = "changelog";
        } else if (bigwigs && bigwigsSource) {
            sourceSelect.value = bigwigsSource;
            bigwigsSource = "";
        }
    }

    function updatePlan({bigwigs, source, checkedIn, changelog, tag, folder, sequence, channel, locale, optionalDependency}) {
        const input = {
            changelog: changelog || "Changelog path",
            github: "GitHub release notes",
            tag: "Annotated Git tag",
            provider: "Checked-in Lua",
            bigwigs: changelog || "BigWigs commits"
        };
        el("workflowInput").textContent = input[source];
        el("workflowTrigger").textContent = source === "github" ? "On release" :
            sequence || checkedIn ? "On tag" : "Tag " + tag;
        el("workflowOperation").textContent = checkedIn ? "Validate" : "Generate";
        el("workflowArchive").textContent = bigwigs ? ".release/*.zip" : folder + ".zip";
        el("workflowVerify").textContent = bigwigs ? "Verify all ZIPs" : "Verify";
        const relation = bigwigs && optionalDependency ? " · Optional dependency" : "";
        el("workflowSummary").textContent = (locale || "Locale") + " · " + channel + relation;
        el("workflowExisting").href = "https://github.com/simonjacknine/addongazette/blob/main/docs/" +
            (bigwigs ? "BIGWIGS.md#add-gazette-to-a-release-job" : "GENERATION.md#add-to-an-existing-build");

        // Animate a new route through the build once, never on every keystroke.
        const plan = [bigwigs, source, sequence].join("/");
        if (plan === previousPlan) return;
        previousPlan = plan;
        if (!GazetteScene.moving()) return;
        Array.from(el("workflowPlan").children).forEach((row, i) => {
            row.animate?.([{opacity: 0.3, transform: "translateY(-8px)"}, {opacity: 1, transform: "none"}],
                {duration: 320, delay: i * 95, easing: "ease-out", fill: "backwards"});
        });
    }

    function showJobSteps(steps, valid, bigwigs) {
        el("workflowSnippets").hidden = !steps;
        el("workflowBefore").textContent = steps?.before || "";
        el("workflowAfter").textContent = steps?.after || "";
        el("workflowJobHint").textContent = !valid
            ? "Enter a valid addon folder and workflow settings to get the steps for your job."
            : !steps
            ? "These settings need additional workflow configuration. Use the complete YAML preview and the integration guide."
            : "Check out the trusted release tag in a clean Linux job with Python 3.12 and Node 24.";
        el("workflowStage").textContent = bigwigs
            ? "Fetch the full history. Use the package root and the default .pkgmeta."
            : "Stage your addon with its final TOC version. Adjust dist/ to match your paths in both steps.";
        el("workflowPackage").textContent = bigwigs
            ? "Package with -d. Match the archive glob to every ZIP you ship, including NoLib."
            : "Package the staged folder, including GazetteProvider.lua. Match the archive path to your ZIP.";
    }

    function workflow() {
        function mappings(id) {
            const result=Object.create(null);
            for (const line of el(id).value.split("\n")) {
                if (!line.trim()) continue;
                const match=line.trim().match(/^([a-z]{2}[A-Z]{2})=(.+)$/);
                if (!match || Object.hasOwn(result,match[1])) throw Error("Use one unique locale=value per line.");
                result[match[1]]=match[2];
            }
            return result;
        }
        const packager=packagerSelect.value;
        const bigwigs=packager==="bigwigs";
        const source=sourceSelect.value;
        const checkedIn=source==="provider";
        const idStrategy=bigwigs && !checkedIn ? el("workflowIds").value : "numeric";
        const sequence=idStrategy==="sequence";
        el("bigwigsSettings").hidden=el("bigwigsGuide").hidden=!bigwigs;
        el("workflowLocaleLabel").textContent=checkedIn ? "Test locale" : "Content language";
        el("idSetting").hidden=el("workflowLanguages").hidden=checkedIn;
        const optionalDependency=!bigwigs || el("workflowDependency").checked;
        el("workflowMetadata").textContent="plain-copy:\n  - GazetteProvider.lua"+
            (optionalDependency ? "\noptional-dependencies:\n  - addon-gazette" : "");
        el("sequenceSettings").hidden=el("sequenceWarning").hidden=!sequence;
        el("suffixSetting").hidden=el("suffixTitle").hidden=bigwigs;
        el("folderHint").textContent=bigwigs
            ? "Match your .pkgmeta package name."
            : "Match the top-level folder and its TOC filename.";
        const addon=el("workflowAddon").value.trim();
        const locale=el("workflowLocale").value.trim();
        const changelog=el(source==="bigwigs" ? "workflowCommitFile" : "workflowLog").value.trim();
        el("changelogSettings").hidden = el("formatSetting").hidden = source!=="changelog";
        el("workflowDraft").hidden = source !== "changelog" || !el("returnDraft").dataset.origin;
        el("commitSetting").hidden = source!=="bigwigs";
        el("sourceHint").hidden = source==="changelog";
        el("sourceHint").textContent = checkedIn
            ? "Validate a trusted Lua file already in Git. Its existing release IDs and translations stay intact."
            : source === "bigwigs"
                ? "Use commit titles or supply an existing BigWigs changelog."
                : "Each build includes one release. Use a changelog for history.";
        const suffix = bigwigs ? "" : el("workflowSuffix").value.trim();
        const channel=el("workflowChannel").value;
        const fixed=channel==="fixed";
        const actionRef=fixed ? el("workflowPin").value.trim() : channel;
        el("workflowPinSetting").hidden=!fixed;
        el("workflowChannelLabel").textContent=fixed ? "Fixed" : "@"+channel;
        el("workflowUpdateHint").textContent=fixed
            ? "Only a full commit SHA guarantees an immutable version. Check that the release supports your selected options."
            : channel==="v1" ? "Get compatible 1.x updates on the next build. Switch major versions manually."
            : "Get tested stable releases on your next build. Your addon version and release tags stay yours.";
        let yaml = "", steps;
        try {
            if (fixed && !GazetteWorkflow.isFixedRef(actionRef)) throw Error("Enter a Gazette Action tag like v1.4.2 or a full commit SHA.");
            const settings = {addon,source,locale,changelog,packager,idStrategy,actionRef,
                optionalDependency,initState:sequence && el("workflowInit").checked,
                formatCheck:source==="changelog" ? el("workflowCheck").value : "off",projectId:el("workflowProject").value.trim(),
                tagSuffix:suffix,translations:checkedIn ? {} : mappings("workflowTranslations"),
                aliases:checkedIn ? {} : mappings("workflowAliases")};
            steps = GazetteWorkflow.steps(settings);
            yaml = GazetteWorkflow.build(settings);
            feedback("workflowStatus","");
            el("workflowStatus").classList.remove("err");
        } catch (error) {
            feedback("workflowStatus",addon ? error.message : "");
            el("workflowStatus").classList.add("err");
        }
        const folder = yaml ? addon : "MyAddon";
        const tag = sequence ? "release" : "vX.Y.Z" + (yaml ? suffix : "");
        el("workflowPath").textContent=".github/workflows/"+workflowFile();
        el("tocHint").textContent=bigwigs ? "each TOC, e.g." : "";
        el("workflowToc").textContent = (bigwigs ? "" : folder + "/") + folder + ".toc";
        el("sequenceWarning").textContent="This workflow needs write access to store IDs and notes on gazette-state/"+folder+
            ". Only use trusted releases." + (source==="github" ? "" : " It runs on every tag without a slash.");
        el("workflowCommand").textContent = "/gazette check " + folder;
        el("workflowTip").textContent = checkedIn
            ? "Match the packaged version exactly, including any leading v."
            : source === "github"
            ? "Publish a GitHub release with notes for " + (sequence ? "your tag" : tag) + "."
            : source === "tag"
                ? "Use the annotated " + tag + " tag message for your notes."
                : source === "bigwigs"
                    ? (changelog ? "Include the BigWigs Markdown file in your tagged commit."
                        : "Push a " + tag + " tag. BigWigs prepares the commit changelog with -d -z before Gazette reads it.")
                    : "Push a " + tag + " tag matching a changelog entry.";
        updatePlan({bigwigs, source, checkedIn, changelog, tag, folder, sequence,
            channel: el("workflowChannelLabel").textContent, locale, optionalDependency});
        showJobSteps(steps, !!yaml, bigwigs);
        el("yaml").textContent = yaml;
        el("workflowDetails").hidden = el("workflowSave").disabled = el("workflowCopy").disabled = !yaml;
    }
    function workflowFile() {
        return packagerSelect.value==="bigwigs" ? "provider-bigwigs.yml" : "provider-generate.yml";
    }

    function changePackager(name) {
        selectPackager(name);
        const hash = name === "bigwigs" ? "#bigwigs" : "#workflow";
        try {
            history.replaceState(null, "", hash);
        } catch {
            // Some local preview contexts cannot replace their current URL.
            location.hash = hash;
        }
        workflow();
    }
    for (const button of buttons) button.onclick = () => changePackager(button.dataset.packager);
    el("workflow").oninput = event => {
        if (event.target === packagerSelect) return changePackager(packagerSelect.value);
        if (event.target === sourceSelect) bigwigsSource = "";
        workflow();
    };
    el("workflowSave").onclick = () => {
        download(workflowFile(), el("yaml").textContent);
        feedback("workflowStatus", "Save as " + el("workflowPath").textContent + ".");
    };
    el("workflowCopy").onclick = () => copy(el("yaml"), msg => feedback("workflowStatus", msg));
    el("copyWorkflowLine").onclick = () => copy(el("workflowLine"));
    for (const id of ["Before", "After"]) {
        const button = el("copyWorkflow" + id);
        const label = button.textContent;
        button.onclick = () => copy(el("workflow" + id), message => {
            button.textContent = message;
            setTimeout(() => button.textContent = label, 1600);
        });
    }
    return {
        enter(bigwigs) {
            selectPackager(bigwigs ? "bigwigs" : "standalone");
            workflow();
        }
    };
};
