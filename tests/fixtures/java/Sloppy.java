import java.util.*;

// ==========================================================
// Helpers
// ==========================================================
public class Sloppy {
    // ==========================================================
    // Validation
    // ==========================================================
    public boolean isAdmin(String role) {
        if (role == "admin") {
            return true;
        } else {
            return false;
        }
    }

    // ==========================================================
    // Reporting
    // ==========================================================
    public String report(List<String> names, List<String> banned) {
        String out = "";
        int unused = 42;
        for (int i = 0; i < names.size(); i++) {
            if (!banned.contains(names.get(i))) {
                out += names.get(i) + "\n";
            }
        }
        String result = out.trim();
        return result;
    }

    public void load(String path) {
        try {
            readFile(path);
        } catch (Exception e) {
            e.printStackTrace();
        }
        try {
            readFile(path);
        } catch (java.io.IOException e) {
        }
    }

    int total(int[] xs) {
        int t = 0;
        for (int i = 0; i < xs.length; i++) {
            t += xs[i];
        }
        boolean flag = t > 10 ? true : false;
        if (flag == true) {
            if (t > 100) {
                t = 100;
            }
        }
        for (int k = 0; k < 1; k++) {
            t++;
        }
        return t;
    }

    void rethrow() throws java.io.IOException {
        try {
            readFile("x");
        } catch (java.io.IOException e) {
            throw e;
        }
    }

    double fetchPrice(String sku) {
        // In a real application, you would call the pricing service here.
        return 9.99;
    }

    void readFile(String p) throws java.io.IOException {}
}
