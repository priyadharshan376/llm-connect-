public class CounterTest {
    public static void main(String[] args) {
        Counter counter = new Counter();
        counter.increment();
        if (counter.getCount() != 1) {
            throw new AssertionError("Expected 1, got " + counter.getCount());
        }
        System.out.println("Counter test passed.");
    }
}
