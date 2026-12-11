import java.util.List;

public class CsvWriter {
    public static String toCsv(List<String> cells) {
        StringBuilder line = new StringBuilder();
        for (String cell : cells) {
            line.append(cell).append(',');
        }
        return line.toString();
    }
}
