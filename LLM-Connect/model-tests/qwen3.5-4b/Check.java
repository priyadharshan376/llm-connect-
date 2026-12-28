public class Check {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
        System.out.println("PASS " + label);
    }
    public static void main(String[] args) {
        Library l = new Library();
        l.registerMember("m"); l.registerMember("n");
        for (int i=1; i<=4; i++) l.addBook("b"+i);
        l.addBook("b1");
        check(!l.borrowBook("missing", "b1"), "unknown member");
        check(!l.borrowBook("m", "missing"), "unknown book");
        check(l.borrowBook("m", "b1"), "first borrow");
        check(!l.borrowBook("n", "b1"), "duplicate book stays unavailable");
        check(!l.returnBook("n", "b1"), "wrong owner rejected");
        check(l.borrowBook("m", "b2"), "second borrow");
        check(l.borrowBook("m", "b3"), "third borrow");
        check(!l.borrowBook("m", "b4"), "limit enforced");
        check(l.returnBook("m", "b1"), "return");
        check(!l.returnBook("m", "b1"), "repeat return rejected");
        check(l.borrowBook("n", "b1"), "borrow after return");
        check(l.borrowBook("m", "b4"), "capacity restored");
    }
}
