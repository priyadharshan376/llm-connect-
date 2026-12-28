// Additional independent checks for generated Library implementations.
class EdgeChecks {
    static int passed = 0;
    static void check(String name, java.util.function.BooleanSupplier test) {
        try {
            if (test.getAsBoolean()) { passed++; System.out.println("PASS " + name); }
            else System.out.println("FAIL " + name);
        } catch (RuntimeException e) { System.out.println("FAIL " + name + " " + e.getClass().getSimpleName()); }
    }
    public static void main(String[] args) {
        check("return then reborrow", () -> {
            Library l = new Library(); l.addBook("b"); l.registerMember("m");
            return l.borrowBook("m", "b") && l.returnBook("m", "b") && l.borrowBook("m", "b") && l.returnBook("m", "b");
        });
        check("overlapping member and book IDs", () -> {
            Library l = new Library(); l.addBook("m"); l.addBook("b"); l.registerMember("m"); l.registerMember("b");
            return l.borrowBook("m", "b") && l.borrowBook("b", "m");
        });
        check("duplicate member preserves loans", () -> {
            Library l = new Library(); l.addBook("b"); l.registerMember("m");
            if (!l.borrowBook("m", "b")) return false;
            l.registerMember("m"); return l.returnBook("m", "b");
        });
        check("null IDs rejected", () -> {
            Library l = new Library(); l.addBook(null); l.registerMember(null);
            return !l.borrowBook(null, null) && !l.returnBook(null, null);
        });
        System.out.println("Passed " + passed + "/4");
    }
}
