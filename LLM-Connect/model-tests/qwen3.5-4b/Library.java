import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.HashSet;

public class Library {
    private Map<String, String> members; // memberId -> memberName (or any data)
    private Map<String, String> books;   // bookId -> bookTitle (or any data)
    private Map<String, Set<String>> borrowedBooks; // memberId -> set of bookIds
    private int maxBorrowLimit = 3;

    public Library() {
        members = new HashMap<>();
        books = new HashMap<>();
        borrowedBooks = new HashMap<>();
    }

    public boolean addBook(String id) {
        if (id == null || id.isEmpty()) {
            return false;
        }
        // Check for duplicate ID
        if (books.containsKey(id)) {
            return false;
        }
        books.put(id, "Unknown Title"); // Default title or logic to set actual title
        return true;
    }

    public boolean registerMember(String id) {
        if (id == null || id.isEmpty()) {
            return false;
        }
        // Check for duplicate ID
        if (members.containsKey(id)) {
            return false;
        }
        members.put(id, "Unknown Member"); // Default member data
        borrowedBooks.put(id, new HashSet<>());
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

        // Check if book exists
        if (!books.containsKey(bookId)) {
            return false;
        }

        Set<String> borrowedSet = borrowedBooks.getOrDefault(memberId, new HashSet<>());
        
        // Check if member already has max limit
        if (borrowedSet.size() >= maxBorrowLimit) {
            return false;
        }

        // Check if book is already borrowed by anyone (optional strict rule based on "available")
        // Assuming "available" means not borrowed by anyone currently.
        // If we want to allow multiple people borrowing the same book, remove this check.
        for (String member : members.keySet()) {
            Set<String> theirBooks = borrowedBooks.get(member);
            if (theirBooks != null && theirBooks.contains(bookId)) {
                return false; // Book is not available
            }
        }

        // Add book to member's list
        borrowedSet.add(bookId);
        borrowedBooks.put(memberId, borrowedSet);
        
        return true;
    }

    public boolean returnBook(String memberId, String bookId) {
        if (memberId == null || bookId == null) {
            return false;
        }

        Set<String> borrowedSet = borrowedBooks.get(memberId);
        if (borrowedSet == null) {
            return false; // Member has no records or not found in map
        }

        if (!borrowedSet.contains(bookId)) {
            return false; // Book was not borrowed by this member
        }

        borrowedSet.remove(bookId);
        return true;
    }
}
