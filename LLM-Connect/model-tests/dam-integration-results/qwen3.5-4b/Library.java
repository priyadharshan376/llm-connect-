import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class Library {
    private Map<String, String> members; // memberId -> memberName (or any data)
    private Map<String, String> books;   // bookId -> bookTitle (or any data)
    private Map<String, List<String>> borrowedBooks; // memberId -> list of bookIds
    private int MAX_BOOKS_PER_MEMBER = 3;

    public Library() {
        members = new HashMap<>();
        books = new HashMap<>();
        borrowedBooks = new HashMap<>();
    }

    public boolean addBook(String id) {
        if (id == null || id.isEmpty()) {
            return false;
        }
        // Check if book already exists to prevent duplicates
        if (books.containsKey(id)) {
            return false;
        }
        books.put(id, "Available");
        return true;
    }

    public boolean registerMember(String id) {
        if (id == null || id.isEmpty()) {
            return false;
        }
        // Check if member already exists to prevent duplicates
        if (members.containsKey(id)) {
            return false;
        }
        members.put(id, "Registered");
        return true;
    }

    public boolean borrowBook(String memberId, String bookId) {
        if (memberId == null || bookId == null) {
            return false;
        }

        // Check if member exists
        if (!members.containsKey(memberId)) {
            return false;
        }

        // Check if book exists and is available
        if (!books.containsKey(bookId)) {
            return false;
        }

        String status = books.get(bookId);
        if (!"Available".equals(status)) {
            return false;
        }

        // Initialize borrowed list for member if not exists
        List<String> borrowedList = borrowedBooks.computeIfAbsent(memberId, k -> new ArrayList<>());

        // Check limit
        if (borrowedList.size() >= MAX_BOOKS_PER_MEMBER) {
            return false;
        }

        // Update book status
        books.put(bookId, "Borrowed");

        // Add to member's borrowed list
        borrowedList.add(bookId);

        return true;
    }

    public boolean returnBook(String memberId, String bookId) {
        if (memberId == null || bookId == null) {
            return false;
        }

        // Check if member exists
        if (!members.containsKey(memberId)) {
            return false;
        }

        // Check if book exists
        if (!books.containsKey(bookId)) {
            return false;
        }

        // Check if the book was borrowed by this specific member
        List<String> borrowedList = borrowedBooks.getOrDefault(memberId, new ArrayList<>());
        boolean isBorrowedByMember = borrowedList.contains(bookId);

        if (!isBorrowedByMember) {
            return false;
        }

        // Update book status back to available
        books.put(bookId, "Available");

        // Remove from member's borrowed list
        borrowedList.remove(Integer.valueOf(bookId));

        return true;
    }
}
