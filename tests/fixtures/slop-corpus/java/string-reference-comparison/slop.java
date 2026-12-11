import java.util.Scanner;

public class Menu {
    public static String choose(Scanner in) {
        String answer = in.nextLine().trim();
        if (answer == "yes") {
            return "Starting the game";
        } else if (answer != "no") {
            return "Please answer yes or no";
        }
        return "Goodbye";
    }
}
