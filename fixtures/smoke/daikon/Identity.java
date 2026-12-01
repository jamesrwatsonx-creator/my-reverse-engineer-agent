public class Identity {
    public static int identity(int value) {
        return value;
    }

    public static void main(String[] args) {
        for (int value = -100; value <= 100; value++) {
            identity(value);
        }
    }
}
