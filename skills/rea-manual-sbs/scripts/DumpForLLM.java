import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Data;
import ghidra.program.model.listing.DataIterator;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.Symbol;
import ghidra.program.model.symbol.SymbolIterator;

import java.io.BufferedWriter;
import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * DumpForLLM.java — Skrip Ghidra Headless generik untuk mengekstrak ringkasan
 * statis & pseudocode C ramah jendela konteks LLM ke dalam file Markdown.
 *
 * Pemakaian:
 *   DumpForLLM.java <output_md_path> <max_funcs> <anchor1> [anchor2 ...]
 *
 * Format anchor:
 *   - addr:<hex>   : Alamat fungsi eksplisit (contoh: addr:0x14001f1a0, addr:ram:14001f1a0)
 *                    Diproses lebih dulu dan mendapat prioritas tertinggi.
 *   - str:<needle> : Pencarian khusus Defined Strings -> XREFs (aman untuk awalan '-')
 *   - sym:<needle> : Pencarian khusus Symbol Table (Export/Import/API) -> Fungsi & XREFs
 *   - <needle>     : Pencarian gabungan (Defined Strings DAN Symbol Table)
 *
 * Kompatibel dengan Ghidra 12.1.x (JDK 21).
 */
public class DumpForLLM extends GhidraScript {

    private static final int MAX_CALLERS = 10;
    private static final int MAX_CALLEES = 15;
    private static final int DECOMP_TIMEOUT_SEC = 30;

    private static String formatAddr(Address addr) {
        if (addr == null) {
            return "unknown";
        }
        String raw = addr.toString();
        if (raw.startsWith("0x") || raw.startsWith("0X") || raw.contains(":")) {
            return raw;
        }
        return "0x" + raw;
    }

    private void addMatch(Map<Function, Set<String>> map, Function f, String reason) {
        if (f == null || f.isExternal() || f.isThunk()) {
            return;
        }
        map.computeIfAbsent(f, k -> new LinkedHashSet<>()).add(reason);
    }

    private Function resolveConcreteFunction(Address addr) {
        if (addr == null) {
            return null;
        }
        Function f = getFunctionAt(addr);
        if (f == null) {
            f = getFunctionContaining(addr);
        }
        if (f != null && f.isThunk()) {
            Function thunked = f.getThunkedFunction(true);
            if (thunked != null && !thunked.isExternal()) {
                return thunked;
            }
        }
        return f;
    }

    private Address parseAddressFlexible(String rawAddr) {
        String trimmed = rawAddr.trim();
        Address parsed = toAddr(trimmed);
        if (parsed != null) {
            return parsed;
        }
        String cleanHex = trimmed;
        if (cleanHex.startsWith("0x") || cleanHex.startsWith("0X")) {
            cleanHex = cleanHex.substring(2);
        }
        if (!cleanHex.isEmpty() && cleanHex.matches("[0-9a-fA-F]+")) {
            try {
                long val = Long.parseUnsignedLong(cleanHex, 16);
                return toAddr(val);
            } catch (NumberFormatException ignored) {
                return null;
            }
        }
        return null;
    }

    private void addCallersOfAddress(Map<Function, Set<String>> map, Address targetAddr, String reason) {
        for (Reference r : getReferencesTo(targetAddr)) {
            Function fRef = getFunctionContaining(r.getFromAddress());
            if (fRef != null && fRef.isThunk()) {
                addCallersOfAddress(map, fRef.getEntryPoint(), reason);
            } else if (fRef != null) {
                addMatch(map, fRef, reason);
            }
        }
    }

    private boolean isImportLikeSymbol(Symbol s) {
        if (s.isExternal()) {
            return true;
        }
        String name = s.getName();
        return name.startsWith("__imp_") || name.startsWith("_imp_");
    }

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 3) {
            printerr("Pemakaian: DumpForLLM.java <output_md_path> <max_funcs> <anchor1> [anchor2 ...]");
            throw new IllegalArgumentException(
                    "Argumen kurang: butuh minimal 3 argumen (<output_md_path> <max_funcs> <anchor1>).");
        }

        String outPath = args[0];
        int maxFuncs;
        try {
            maxFuncs = Integer.parseInt(args[1].trim());
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("max_funcs harus berupa bilangan bulat positif: " + args[1], e);
        }
        if (maxFuncs <= 0) {
            throw new IllegalArgumentException("max_funcs harus > 0, diterima: " + maxFuncs);
        }

        File outFile = new File(outPath);
        File parentDir = outFile.getAbsoluteFile().getParentFile();
        if (parentDir != null && !parentDir.exists() && !parentDir.mkdirs()) {
            throw new IllegalStateException("Gagal membuat direktori output: " + parentDir.getAbsolutePath());
        }

        List<String> allAnchorArgs = new ArrayList<>();
        List<String> addrAnchors = new ArrayList<>();
        List<String> stringNeedles = new ArrayList<>();
        List<String> symbolNeedles = new ArrayList<>();

        for (int i = 2; i < args.length; i++) {
            String raw = args[i];
            if (raw == null) {
                continue;
            }
            String trimmed = raw.trim();
            if (trimmed.isEmpty()) {
                continue;
            }
            allAnchorArgs.add(trimmed);
            String lower = trimmed.toLowerCase(Locale.ROOT);
            if (lower.startsWith("addr:")) {
                addrAnchors.add(trimmed.substring(5).trim());
            } else if (lower.startsWith("str:")) {
                String needle = trimmed.substring(4);
                if (!needle.isEmpty()) {
                    stringNeedles.add(needle);
                }
            } else if (lower.startsWith("sym:")) {
                String needle = trimmed.substring(4);
                if (!needle.isEmpty()) {
                    symbolNeedles.add(needle);
                }
            } else {
                stringNeedles.add(trimmed);
                symbolNeedles.add(trimmed);
            }
        }

        Map<Function, Set<String>> matched = new LinkedHashMap<>();
        Map<Function, Integer> addrPriorityOrder = new LinkedHashMap<>();
        List<String> unresolvedAddrs = new ArrayList<>();

        // 1. Alamat eksplisit (addr:<hex>) — prioritas tertinggi
        for (int idx = 0; idx < addrAnchors.size(); idx++) {
            String rawAddr = addrAnchors.get(idx);
            Address addr = parseAddressFlexible(rawAddr);
            if (addr == null) {
                unresolvedAddrs.add(rawAddr + " (format alamat tidak valid)");
                continue;
            }
            Function fn = resolveConcreteFunction(addr);
            if (fn == null || fn.isExternal()) {
                unresolvedAddrs.add(rawAddr + " (tidak ada fungsi internal di " + formatAddr(addr) + ")");
                continue;
            }
            addMatch(matched, fn, "addr:" + rawAddr);
            addrPriorityOrder.putIfAbsent(fn, idx);
        }

        // 2. Defined Strings -> XREFs
        if (!stringNeedles.isEmpty()) {
            List<String> stringNeedlesLower = new ArrayList<>(stringNeedles.size());
            for (String n : stringNeedles) {
                stringNeedlesLower.add(n.toLowerCase(Locale.ROOT));
            }
            DataIterator dit = currentProgram.getListing().getDefinedData(true);
            while (dit.hasNext() && !monitor.isCancelled()) {
                Data d = dit.next();
                if (!d.hasStringValue()) {
                    continue;
                }
                Object obj = d.getValue();
                if (obj == null) {
                    continue;
                }
                String lowVal = String.valueOf(obj).toLowerCase(Locale.ROOT);
                for (int i = 0; i < stringNeedles.size(); i++) {
                    if (lowVal.contains(stringNeedlesLower.get(i))) {
                        String reason = "str:" + stringNeedles.get(i);
                        for (Reference r : getReferencesTo(d.getAddress())) {
                            addMatch(matched, getFunctionContaining(r.getFromAddress()), reason);
                        }
                    }
                }
            }
        }

        // 3. Symbol Table (Export DLL & Import API) -> Fungsi langsung & XREFs (termasuk thunk & IAT slot PE64)
        if (!symbolNeedles.isEmpty()) {
            List<String> symbolNeedlesLower = new ArrayList<>(symbolNeedles.size());
            for (String n : symbolNeedles) {
                symbolNeedlesLower.add(n.toLowerCase(Locale.ROOT));
            }
            SymbolIterator sit = currentProgram.getSymbolTable().getAllSymbols(true);
            while (sit.hasNext() && !monitor.isCancelled()) {
                Symbol s = sit.next();
                String sname = s.getName();
                String lowName = sname.toLowerCase(Locale.ROOT);
                boolean matchedAny = false;
                for (String needleLow : symbolNeedlesLower) {
                    if (lowName.contains(needleLow)) {
                        matchedAny = true;
                        break;
                    }
                }
                if (!matchedAny) {
                    continue;
                }

                boolean importLike = isImportLikeSymbol(s);
                String refReason = (importLike ? "api:" : "sym:") + sname;

                Function fAt = getFunctionAt(s.getAddress());
                if (fAt != null) {
                    if (fAt.isThunk()) {
                        addCallersOfAddress(matched, fAt.getEntryPoint(), "api:" + sname);
                    } else if (!fAt.isExternal()) {
                        addMatch(matched, fAt, "sym:" + sname);
                    }
                }

                for (Reference r : getReferencesTo(s.getAddress())) {
                    Function fRef = getFunctionContaining(r.getFromAddress());
                    if (fRef != null && fRef.isThunk()) {
                        addCallersOfAddress(matched, fRef.getEntryPoint(), "api:" + sname);
                    } else if (fRef != null) {
                        addMatch(matched, fRef, refReason);
                    } else {
                        // Kasus IAT pointer slot PE64 (mis. CALL qword ptr [IAT]): ikuti 1 hop XREF ke alamat pointer
                        addCallersOfAddress(matched, r.getFromAddress(), refReason);
                    }
                }
            }
        }

        // Urutkan: (1) addr: eksplisit sesuai urutan input, (2) jumlah alasan unik terbanyak, (3) alamat entry ascending
        List<Map.Entry<Function, Set<String>>> ordered = new ArrayList<>(matched.entrySet());
        ordered.sort(Comparator
                .comparingInt((Map.Entry<Function, Set<String>> e) ->
                        addrPriorityOrder.getOrDefault(e.getKey(), Integer.MAX_VALUE))
                .thenComparing(Comparator.comparingInt((Map.Entry<Function, Set<String>> e) ->
                        e.getValue().size()).reversed())
                .thenComparing(e -> e.getKey().getEntryPoint()));

        int totalMatched = ordered.size();
        int toShow = Math.min(totalMatched, maxFuncs);

        DecompInterface ifc = new DecompInterface();
        try {
            ifc.openProgram(currentProgram);
            try (PrintWriter pw = new PrintWriter(
                    new BufferedWriter(new OutputStreamWriter(new FileOutputStream(outFile), StandardCharsets.UTF_8)))) {

                pw.println("# Static Dump: " + currentProgram.getName());
                pw.println("- Architecture: " + currentProgram.getLanguageID()
                        + " (" + currentProgram.getCompilerSpec().getCompilerSpecID() + ")");
                pw.println("- Image Base: " + formatAddr(currentProgram.getImageBase()));
                pw.println("- Anchors: " + String.join(", ", allAnchorArgs));
                if (!unresolvedAddrs.isEmpty()) {
                    pw.println("- Unresolved Address Anchors: " + String.join("; ", unresolvedAddrs));
                }
                pw.println("- Total Matched Functions: " + totalMatched
                        + " (showing " + toShow + ", max " + maxFuncs + ")");

                for (int i = 0; i < toShow && !monitor.isCancelled(); i++) {
                    Map.Entry<Function, Set<String>> entry = ordered.get(i);
                    Function f = entry.getKey();
                    Set<String> reasons = entry.getValue();

                    pw.println();
                    pw.println("## " + f.getName() + " @ " + formatAddr(f.getEntryPoint()));
                    pw.println("- Matched via: `" + String.join("`, `", reasons) + "`");

                    List<Function> callerFuncs = new ArrayList<>(f.getCallingFunctions(monitor));
                    callerFuncs.sort(Comparator.comparing(Function::getEntryPoint));
                    List<String> callerLabels = new ArrayList<>();
                    for (Function c : callerFuncs) {
                        if (callerLabels.size() >= MAX_CALLERS) {
                            break;
                        }
                        callerLabels.add(c.getName() + "@" + formatAddr(c.getEntryPoint()));
                    }
                    pw.println("- Callers (" + callerFuncs.size() + ", max " + MAX_CALLERS + "): "
                            + (callerLabels.isEmpty() ? "(none)" : String.join(", ", callerLabels)));

                    List<Function> calleeFuncs = new ArrayList<>(f.getCalledFunctions(monitor));
                    calleeFuncs.sort(Comparator.comparingInt((Function c) -> c.isExternal() ? 1 : 0)
                            .thenComparing((Function c) -> c.getEntryPoint())
                            .thenComparing((Function c) -> c.getName()));
                    List<String> calleeLabels = new ArrayList<>();
                    for (Function c : calleeFuncs) {
                        if (calleeLabels.size() >= MAX_CALLEES) {
                            break;
                        }
                        if (c.isExternal()) {
                            calleeLabels.add(c.getName());
                        } else {
                            calleeLabels.add(c.getName() + "@" + formatAddr(c.getEntryPoint()));
                        }
                    }
                    pw.println("- Callees (" + calleeFuncs.size() + ", max " + MAX_CALLEES + "): "
                            + (calleeLabels.isEmpty() ? "(none)" : String.join(", ", calleeLabels)));

                    DecompileResults res = ifc.decompileFunction(f, DECOMP_TIMEOUT_SEC, monitor);
                    if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null) {
                        String cCode = res.getDecompiledFunction().getC();
                        pw.println("```c");
                        pw.println(cCode);
                        pw.println("```");
                    } else {
                        String err = (res != null && res.getErrorMessage() != null && !res.getErrorMessage().isBlank())
                                ? res.getErrorMessage().trim()
                                : "timeout/unknown";
                        pw.println("_Decompilation skipped/failed: " + err + "._");
                    }
                }

                if (totalMatched > maxFuncs) {
                    pw.println();
                    pw.println("## Truncated Functions (not decompiled)");
                    for (int i = maxFuncs; i < totalMatched; i++) {
                        Map.Entry<Function, Set<String>> entry = ordered.get(i);
                        Function f = entry.getKey();
                        pw.println("- `" + f.getName() + "` @ `" + formatAddr(f.getEntryPoint())
                                + "` — matched via `" + String.join("`, `", entry.getValue()) + "`");
                    }
                }
            }
        } finally {
            ifc.dispose();
        }

        println("DumpForLLM selesai: " + outFile.getAbsolutePath()
                + " (" + toShow + "/" + totalMatched + " fungsi ditulis)");
    }
}
