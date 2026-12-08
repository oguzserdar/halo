module tick_div5 (
  input clk,
  input rst,
  input en,
  output reg [2:0] phase,
  output reg tick
);
  always @(posedge clk) begin
    if (rst) begin
      phase <= 3'd0;
      tick <= 1'b0;
    end else if (en) begin
      tick <= (phase == 3'd4);
      phase <= (phase == 3'd4) ? 3'd0 : phase + 3'd1;
    end else begin
      tick <= 1'b0;
    end
  end
endmodule
