import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class Moderation {
    public static List<String> allowed(List<String> users, List<String> banned) {
        Set<String> bannedSet = new HashSet<>(banned);
        List<String> out = new ArrayList<>();
        for (String user : users) {
            if (!bannedSet.contains(user)) {
                out.add(user);
            }
        }
        return out;
    }
}
