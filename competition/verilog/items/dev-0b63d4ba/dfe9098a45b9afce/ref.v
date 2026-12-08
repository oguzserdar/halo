module core_524d64 (
    input clk,
    input clr,
    input sig_in,
    output reg sig_out
);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (clr) begin sig_out <= 1'b0; cnt <= 3'd0; end
    else begin
      if (sig_in == sig_out) begin cnt <= 3'd0; end
      else if (cnt == 3'd6) begin sig_out <= sig_in; cnt <= 3'd0; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
