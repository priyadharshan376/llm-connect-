import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class Library {
    private Map<String, Boolean> books;
    private Map<String, Set<String>> members;
    private Map<String, Set<String>> borrowedBooks;

    public Library() {
        books = new HashMap<>();
        members = new HashMap<>();
        borrowedBooks = new HashMap<>();
    }

    public boolean addBook(String id) {
        if (books.containsKey(id)) {
            return false;
        }
        books.put(id, true);
        return true;
    }

    public boolean registerMember(String id) {
        if (members.containsKey(id)) {
            return false;
        }
        members.put(id, new HashSet<>());
        return true;
    }

    public boolean borrowBook(String memberId, String bookId) {
        if (!members.containsKey(memberId) || !books.containsKey(bookId) || !books.get(bookId)) {
            return false;
        }
        if (borrowedBooks.containsKey(memberId) && borrowedBooks.get(memberId).size() >= 3) {
            return false;
        }
        if (!borrowedBooks.containsKey(memberId)) {
            borrowedBooks.put(memberId, new HashSet<>());
        }
        borrowedBooks.get(memberId).add(bookId);
        books.put(bookId, false);
        members.get(memberId).add(bookId);
        return true;
    }

    public boolean returnBook(String memberId, String bookId) {
        if (!members.containsKey(memberId) || !borrowedBooks.containsKey(memberId) || !borrowedBooks.get(memberId).contains(bookId)) {
            return false;
        }
        borrowedBooks.get(memberId).remove(bookId);
        books.put(bookId, true);
        members.get(memberId).remove(bookId);
        return true;
    }
}
