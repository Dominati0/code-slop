import java.util.List;

public class CsvWriter {
    public static String toCsv(List<String> cells) {
        String line = "";
        for (String cell : cells) {
            line += cell + ",";
        }
        return line;
    }
}
