module sipo_shift8 (
  input clk,
  input rst,
  input en,
  input din,
  output reg [7:0] q,
  output reg valid
);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (rst) begin
      q <= 8'd0;
      cnt <= 3'd0;
      valid <= 1'b0;
    end else if (en) begin
      q <= {q[6:0], din};
      cnt <= cnt + 3'd1;
      valid <= (cnt == 3'd7);
    end else begin
      valid <= 1'b0;
    end
  end
endmodule
