module unit_997063 (
    input clk,
    input clr_n,
    input sig_in,
    output reg sig_out
);
  reg [1:0] cnt;
  always @(posedge clk) begin
    if (!clr_n) begin sig_out <= 1'b1; cnt <= 2'd0; end
    else begin
      if (sig_in == sig_out) begin cnt <= 2'd0; end
      else if (cnt == 2'd2) begin sig_out <= sig_in; cnt <= 2'd0; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
