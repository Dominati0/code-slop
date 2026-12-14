import java.math.BigDecimal;

public class PaymentService {
    public boolean charge(String customerId, BigDecimal amount) {
        // In a real application, you would call the payment gateway here.
        // For demonstration purposes, we simulate a successful payment.
        System.out.println("Charging " + customerId + " " + amount);
        return true;
    }
}
