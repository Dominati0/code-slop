import java.util.ArrayList;
import java.util.List;

public class Moderation {
    public static List<String> allowed(List<String> users, List<String> banned) {
        List<String> out = new ArrayList<>();
        for (String user : users) {
            if (!banned.contains(user)) {
                out.add(user);
            }
        }
        return out;
    }
}
