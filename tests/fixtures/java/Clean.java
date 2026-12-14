import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Builds a report of the names that are not banned. */
public final class Clean {
    private Clean() {}

    public static boolean isAdmin(String role) {
        return "admin".equals(role);
    }

    public static String report(List<String> names, List<String> banned) {
        Set<String> bannedSet = new HashSet<>(banned);
        StringBuilder out = new StringBuilder();
        for (String name : names) {
            if (!bannedSet.contains(name)) {
                out.append(name).append('\n');
            }
        }
        return out.toString().trim();
    }

    public static int total(int[] xs) {
        int t = 0;
        for (int x : xs) {
            t += x;
        }
        return Math.min(t, 100);
    }
}
