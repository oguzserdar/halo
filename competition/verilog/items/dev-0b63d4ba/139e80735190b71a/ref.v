module cell_00d16f (
    input clk,
    input clr_n,
    input sig_in,
    output reg sig_out,
    output reg evt
);
  reg [1:0] cnt;
  always @(posedge clk) begin
    if (!clr_n) begin sig_out <= 1'b0; cnt <= 2'd0; evt <= 1'b0; end
    else begin
      evt <= 1'b0;
      if (sig_in == sig_out) begin cnt <= 2'd0; end
      else if (cnt == 2'd1) begin sig_out <= sig_in; cnt <= 2'd0; evt <= !sig_in; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
