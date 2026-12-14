import java.util.Scanner;

public class Menu {
    public static String choose(Scanner in) {
        String answer = in.nextLine().trim();
        if ("yes".equals(answer)) {
            return "Starting the game";
        } else if (!"no".equals(answer)) {
            return "Please answer yes or no";
        }
        return "Goodbye";
    }
}
