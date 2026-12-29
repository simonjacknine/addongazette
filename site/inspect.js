"use strict";

// Bounded structural inspection. Read only the ZIP index, the relevant headers
// and TOCs. Lua files stay opaque, including for downloaded third-party ZIPs.
const GazetteInspect = (() => {
    const maxTOC = 256 * 1024;
    const provider = "GazetteProvider.lua";
    // Keep in sync with tools/bigwigs_zip.py, including WoW Forever.
    const suffix = /[-_](Mainline|Classic|Vanilla|BCC|TBC|Wrath|WOTLKC|Cata|Mists|Camelot)$/i;
    const validFolder = name => name.length <= 128 && /^!*[A-Za-z0-9_-]+$/.test(name);

    function check(ok, text = "Incomplete or unsupported ZIP. Choose the game ZIP or a TOC.") {
        if (!ok) throw Error(text);
    }
    function decode(data) {
        try {
            return new TextDecoder("utf-8", {fatal:true}).decode(data);
        } catch {
            throw Error("Use UTF-8 filenames and TOCs.");
        }
    }
    async function bytes(file, pos, len) {
        check(pos >= 0 && pos + len <= file.size);
        return new Uint8Array(await file.slice(pos, pos + len).arrayBuffer());
    }
    const u16 = (b, i) => b[i] | b[i+1]<<8;
    const u32 = (b, i) => u16(b,i) + 65536 * u16(b,i+2);

    function crc(data) {
        let c = -1;
        for (const byte of data) {
            c ^= byte;
            for (let n=0; n<8; n++) c = (c >>> 1) ^ ((c & 1) ? 0xedb88320 : 0);
        }
        return ~c >>> 0;
    }

    // Reject case aliases and file/directory conflicts, even for implicit folders.
    function recordPath(paths, path, directory) {
        for (let depth=0; ; depth++) {
            const slash = path.lastIndexOf("/");
            const part = path.slice(slash+1);
            check(depth < 32 && part && !/[. ]$|[\\:\x00-\x1f\x7f]/.test(part), "Unsupported path in ZIP.");
            const key = path.toLowerCase(), value = path + (directory ? "/" : "");
            if (paths.has(key)) {
                check(paths.get(key) === value, "Conflicting paths or capitalization in ZIP.");
                return;
            }
            check(paths.size < 24000, "ZIP index too large. Choose a TOC instead.");
            paths.set(key, value);
            if (slash < 0) return;
            path = path.slice(0,slash);
            directory = true;
        }
    }

    async function directory(file) {
        // Standard end-of-central-directory record and the longest possible comment.
        const n = Math.min(file.size, 22 + 65535);
        const tail = await bytes(file, file.size - n, n);
        let i = n - 22;
        while (i >= 0 && (u32(tail,i) !== 0x06054b50 || i + 22 + u16(tail,i+20) !== n)) i--;
        check(i >= 0 && !u32(tail,i+4));
        const total = u16(tail,i+10), length = u32(tail,i+12), start = u32(tail,i+16);
        check(total && total === u16(tail,i+8) && start+length === file.size-n+i);
        check(total <= 12000 && length <= 4194304, "ZIP index too large. Choose a TOC instead.");
        const data = await bytes(file, start, length);
        const files = new Map(), seen = new Set(), paths = new Map();
        let at = 0;
        for (let j=0; j<total; j++) {
            check(at+46 <= length && u32(data,at) === 0x02014b50 && !u16(data,at+34));
            const size = u16(data,at+28), type = u16(data,at+40) & 0xf000;
            const end = at + 46 + size;
            check(size > 0 && size <= 1024 && end <= length);
            const full = decode(data.subarray(at+46,end)), dir = full.endsWith("/");
            const path = dir ? full.slice(0,-1) : full;
            check(!type || type === (dir ? 0x4000 : 0x8000), "Use a ZIP with regular files only.");
            check(!seen.has(path), "Duplicate path in ZIP.");
            seen.add(path);
            recordPath(paths, path, dir);
            if (!dir) files.set(path, {
                path, start, flags:u16(data,at+8), method:u16(data,at+10),
                crc:u32(data,at+16), packed:u32(data,at+20), length:u32(data,at+24), pos:u32(data,at+42)
            });
            at = end + u16(data,at+30) + u16(data,at+32);
        }
        check(at === length);
        return files;
    }

    async function locate(file, item) {
        const {path,pos,start,flags,method,packed,length} = item;
        check(!(flags & ~0x080e) && (method === 8 || (!method && packed === length)),
            "Use a standard, unencrypted ZIP.");
        const h = await bytes(file,pos,30);
        check(u32(h,0) === 0x04034b50 && u16(h,6) === flags && u16(h,8) === method);
        // The data-descriptor flag permits a writer to defer sizes and checksum.
        check((flags & 8) || (u32(h,14) === item.crc && u32(h,18) === packed && u32(h,22) === length));
        const n = u16(h,26), offset = pos+30+n+u16(h,28);
        check(n <= 1024 && offset+packed <= start && decode(await bytes(file,pos+30,n)) === path);
        return offset;
    }

    async function readTOC(file, item) {
        const {packed,length,method} = item;
        check(length <= maxTOC && packed <= 2*maxTOC, "TOC exceeds the preview limit.");
        const compressed = await bytes(file, await locate(file,item), packed);
        let result = compressed;
        if (method === 8) {
            let inflate;
            try {
                inflate = new DecompressionStream("deflate-raw");
            } catch {
                throw Error("This browser cannot unpack ZIPs. Select a TOC instead.");
            }
            const reader = new Blob([compressed]).stream().pipeThrough(inflate).getReader();
            result = new Uint8Array(length);
            let pos = 0;
            try {
                while (true) {
                    const {value,done} = await reader.read();
                    if (done) break;
                    if (pos+value.length > length) {
                        await reader.cancel();
                        throw Error();
                    }
                    result.set(value,pos);
                    pos += value.length;
                }
                check(pos === length);
            } catch {
                throw Error("Cannot read compressed TOC. Check the ZIP.");
            }
        }
        check(crc(result) === item.crc, "TOC checksum mismatch.");
        return decode(result);
    }

    function manifests(files) {
        const groups = new Map();
        for (const path of files.keys()) {
            const [dir,name,...rest] = path.split("/");
            if (rest.length || !validFolder(dir) || !name || !/\.toc$/i.test(name)) continue;
            const stem = name.slice(0,-4), base = stem === dir ? dir : stem.replace(suffix,"");
            if (base.toLowerCase() !== dir.toLowerCase()) continue;
            check(base === dir, "Check addon name casing in " + path + ".");
            if (!groups.has(dir)) groups.set(dir,[]);
            groups.get(dir).push(name);
        }
        check(groups.size, "Expected AddonName/AddonName.toc in the game ZIP.");
        check(groups.size <= 256, "Too many addons. Choose a single TOC.");
        return groups;
    }

    async function manifest(file, folder, name, files) {
        const text = files ? await readTOC(file,files.get(folder+"/"+name)) : decode(await bytes(file,0,file.size));
        check(!text.includes("\0"), "Use a UTF-8 TOC.");
        const versions = [], refs = [], warnings = [];
        let conditional = false;
        for (const raw of text.split("\n")) {
            const line = raw.trim();
            const match = /^##\s*Version:\s*(.*)$/i.exec(line);
            if (match) versions.push(match[1]);
            if (!line || line.startsWith("#")) continue;
            const path = line.split("[",1)[0].trim().replace(/\\/g,"/");
            if (!/(^|\/)GazetteProvider\.lua$/i.test(path)) continue;
            if (line.includes("[")) conditional = true;
            else refs.push(path);
        }
        const count = refs.length;
        const version = versions.length === 1 && versions[0].length <= 80 ? versions[0] : "";
        if (!version) warnings.push("Check the Version field.");
        if (!/^[ \t]*##[ \t]*Interface:[ \t]*[1-9]\d*(?=[, \t\r]|$)/im.test(text))
            warnings.push("Check the Interface field.");
        if ((files || version !== "@project-version@") && version.includes("@project-version@")) warnings.push("Unexpanded version token.");
        if (/#@[\w-]+@/.test(text)) warnings.push("Packager directives. Recheck the built ZIP.");
        if (conditional) warnings.push("Conditional provider lines excluded.");
        if (count > 1) warnings.push("Duplicate provider lines.");
        if (refs.some(p=>p !== provider)) warnings.push("Check the provider path and case.");
        // Only offer an edited copy of an unambiguous standalone source TOC.
        const missing = !/GazetteProvider\.lua|#@|\r(?!\n)/i.test(text);
        const canAdd = !files && !warnings.length && missing;
        if (!count) warnings.push("No active GazetteProvider.lua line.");
        let found = false;
        if (files) {
            const item = files.get(folder+"/"+(refs[0] || provider));
            if (item && item.length && item.packed) {
                await locate(file,item);
                found = true;
            } else warnings.push("Provider file missing or empty.");
        }
        const newline = text.includes("\r\n") ? "\r\n" : "\n";
        const append = canAdd ? (text.endsWith("\n") ? "" : newline) + provider + newline : "";
        return {name,version,count,found,warnings,append,missing};
    }

    async function inspect(file, preferredFolder="") {
        const zip = /\.zip$/i.test(file.name), warnings = [], tocs = [];
        let folder, files, names, choices;
        if (zip) {
            files = await directory(file);
            const groups = manifests(files);
            if (groups.size > 1) {
                choices = [...groups.keys()];
                if (!groups.has(preferredFolder)) return {choices};
                folder = preferredFolder;
            } else folder = groups.keys().next().value;
            names = groups.get(folder);
            check(names.length <= 16, "Too many TOCs. Choose a single TOC.");
        } else {
            check(/\.toc$/i.test(file.name), "Choose a .toc or .zip file.");
            check(file.size <= maxTOC, "TOC exceeds 256 KiB.");
            names = [file.name];
            const stem = file.name.slice(0,-4);
            folder = stem === preferredFolder ? stem : stem.replace(suffix,"");
            check(validFolder(folder), "Check the TOC filename and addon folder.");
        }
        const flavors = new Set();
        for (const name of names) {
            const flavor = name.slice(folder.length+1,-4).toLowerCase();
            check(!flavors.has(flavor), "Duplicate TOCs for the same client.");
            flavors.add(flavor);
            tocs.push(await manifest(file,folder,name,files));
        }
        if (new Set(tocs.map(t=>t.version)).size > 1) warnings.push("TOC versions differ.");
        return {folder,tocs,kind:zip?"zip":"toc",choices,warnings};
    }
    return {inspect,validFolder};
})();
